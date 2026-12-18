"""Enter exact opt-in continuation authority only for the request that carries it."""

import json
from functools import wraps
from inspect import signature

from ..authoring_policy.models import AuthoringArtifactV01
from ..workspace import job_dir, sha256_file


def _role(intent: str, source_repair: bool = False) -> str:
    """Permit only one candidate correction and its final QA in this companion."""
    from ..authoring_policy.service import AuthoringBoundaryError

    if source_repair and intent == "material_authoring":
        return "material"
    if intent == "revise_asset":
        return "revision"
    if intent == "visual_qa":
        return "final_qa"
    raise AuthoringBoundaryError("continuation permits only candidate revision and final QA")


def scoped_authoring_continuation(function):
    """Bind exact planning input or persisted request, never a job-wide ambient authority."""
    call_signature = signature(function)

    @wraps(function)
    def invoke(*args, **kwargs):
        """Validate scope before entering authority and always reset it after the call."""
        from ..authoring_policy.continuation import continuation_context, current_continuation
        from ..authoring_policy.service import AuthoringBoundaryError, artifact, contained
        from .models import WorkflowRequest

        arguments = call_signature.bind(*args, **kwargs).arguments
        explicit = arguments.get("authoring_continuation_path")
        job_id = arguments.get("job_id")
        if function.__name__ == "plan_workflow":
            if explicit is None:
                return function(*args, **kwargs)
            if (
                not job_id
                or arguments.get("request_purpose", "production") != "production"
                or arguments.get("authoring_policy", "improvement_first_v1")
                != "improvement_first_v1"
                or arguments.get("execution_policy", "standard") != "standard"
                or arguments.get("delivery_scope") not in {None, "preview_only"}
            ):
                raise AuthoringBoundaryError(
                    "continuation requires explicit Standard production QA scope"
                )
            root = job_dir(str(job_id))
            selected = artifact(root, contained(root, str(explicit)))
            role = _role(
                str(arguments.get("intent", "auto")),
                json.loads(contained(root, selected.path).read_bytes()).get("schema_version")
                == "0.2.0",
            )
            with continuation_context(root, selected, role=role):
                return function(*args, **kwargs)

        root = job_dir(str(job_id))
        workflow_id = arguments.get("workflow_id")
        if workflow_id is None:
            latest = root / "workflows/latest.json"
            if not latest.exists():
                return function(*args, **kwargs)
            workflow_id = json.loads(contained(root, "workflows/latest.json").read_bytes())[
                "workflow_id"
            ]
        relative = f"workflows/{workflow_id}"
        request_path = contained(root, f"{relative}/request.json")
        if not request_path.exists():
            return function(*args, **kwargs)
        request = WorkflowRequest.model_validate_json(request_path.read_bytes())
        selected = request.authoring_continuation
        if selected is None:
            if explicit is not None or current_continuation(root) is not None:
                raise AuthoringBoundaryError(
                    "historical workflow cannot inherit continuation authority"
                )
            return function(*args, **kwargs)
        plan = json.loads(contained(root, f"{relative}/plan.json").read_bytes())
        if (
            request.job_id != root.name
            or request.workflow_id != workflow_id
            or plan["request_sha256"] != sha256_file(request_path)
            or plan["workflow_id"] != workflow_id
            or plan["job_id"] != root.name
        ):
            raise AuthoringBoundaryError("continuation request/plan binding changed")
        if (
            explicit is not None
            and artifact(root, contained(root, str(explicit))).sha256 != selected.sha256
        ):
            raise AuthoringBoundaryError("resume continuation differs from frozen request")
        with continuation_context(
            root,
            AuthoringArtifactV01(path=selected.path, sha256=selected.sha256),
            workflow_id=str(workflow_id),
            role=_role(
                plan["intent"],
                json.loads(contained(root, selected.path).read_bytes()).get("schema_version")
                == "0.2.0",
            ),
        ):
            return function(*args, **kwargs)

    return invoke
