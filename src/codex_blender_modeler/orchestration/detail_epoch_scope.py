"""Bind finite detail epoch authority to exact new requests, never ambient job state."""

import json
from functools import wraps
from inspect import signature

from ..authoring_policy.models import AuthoringArtifactV01
from ..workspace import job_dir, sha256_file


def _role(intent, model=None):
    """Limit the companion to correction and final authoring QA roles."""
    from ..authoring_policy.service import AuthoringBoundaryError

    roles = {"revise_asset": "uv_only", "material_authoring": "material", "visual_qa": "final_qa"}
    if intent not in roles:
        raise AuthoringBoundaryError("detail_epoch excludes this workflow intent")
    if intent == "revise_asset" and getattr(model, "schema_version", None) == "0.5.0":
        return "structural_detail"
    return roles[intent]


def scoped_authoring_detail_epoch(function):
    """Enter only explicitly supplied or immutable request-bound detail epoch authority."""
    call_signature = signature(function)

    @wraps(function)
    def invoke(*args, **kwargs):
        """Revalidate the frozen request, plan and optional explicit path before each call."""
        from ..authoring_policy.detail_epoch import parse_detail_epoch
        from ..authoring_policy.detail_epoch_runtime import active_context, detail_epoch_context
        from ..authoring_policy.service import AuthoringBoundaryError, artifact, contained
        from .models import WorkflowRequest

        arguments = call_signature.bind(*args, **kwargs).arguments
        explicit = arguments.get("authoring_detail_epoch_path")
        job_id = arguments.get("job_id")
        if explicit is not None and (
            arguments.get("authoring_continuation_path") is not None
            or arguments.get("authoring_supplement_path") is not None
        ):
            raise AuthoringBoundaryError("detail_epoch cannot replace or mix a continuation")
        if function.__name__ == "plan_workflow":
            if explicit is None:
                if job_id and active_context(job_dir(str(job_id))) is not None:
                    raise AuthoringBoundaryError("new workflow must explicitly bind detail_epoch")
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
                    "detail_epoch requires explicit Standard authoring scope"
                )
            root = job_dir(str(job_id))
            selected = artifact(root, contained(root, str(explicit)))
            model = parse_detail_epoch(contained(root, selected.path).read_bytes())
            with detail_epoch_context(
                root, selected, role=_role(arguments.get("intent", "auto"), model)
            ):
                return function(*args, **kwargs)

        root = job_dir(str(job_id))
        workflow_id = arguments.get("workflow_id")
        if workflow_id is None:
            latest = contained(root, "workflows/latest.json")
            if not latest.exists():
                return function(*args, **kwargs)
            workflow_id = json.loads(latest.read_bytes())["workflow_id"]
        request_path = contained(root, f"workflows/{workflow_id}/request.json")
        if not request_path.exists():
            return function(*args, **kwargs)
        request = WorkflowRequest.model_validate_json(request_path.read_bytes())
        selected = request.authoring_detail_epoch
        if selected is None:
            if explicit is not None or active_context(root) is not None:
                raise AuthoringBoundaryError(
                    "historical workflow cannot inherit detail_epoch authority"
                )
            return function(*args, **kwargs)
        if request.authoring_continuation is not None or request.authoring_supplement is not None:
            raise AuthoringBoundaryError("mixed detail epoch and continuation authority")
        plan = json.loads(contained(root, f"workflows/{workflow_id}/plan.json").read_bytes())
        if (
            request.job_id != root.name
            or request.workflow_id != workflow_id
            or plan["request_sha256"] != sha256_file(request_path)
            or plan["workflow_id"] != workflow_id
            or plan["job_id"] != root.name
        ):
            raise AuthoringBoundaryError("detail_epoch request/plan binding changed")
        if (
            explicit is not None
            and artifact(root, contained(root, str(explicit))).sha256 != selected.sha256
        ):
            raise AuthoringBoundaryError("resume detail_epoch differs from frozen request")
        model = parse_detail_epoch(contained(root, selected.path).read_bytes())
        with detail_epoch_context(
            root,
            AuthoringArtifactV01(path=selected.path, sha256=selected.sha256),
            workflow_id=str(workflow_id),
            role=_role(plan["intent"], model),
        ):
            return function(*args, **kwargs)

    return invoke
