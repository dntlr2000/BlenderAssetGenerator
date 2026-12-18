#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

DOCTOR_MODE="cli"
SKIP_VISION=0
SKIP_V07=0
SKIP_COMPATIBILITY=0
SKIP_TEXTURE_BAKE=0
RETENTION_POLICY="compact-success"
GATE_STARTED_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --doctor-mode)
      [[ $# -ge 2 ]] || { echo "--doctor-mode requires a value" >&2; exit 2; }
      DOCTOR_MODE="$2"; shift 2 ;;
    --skip-vision) SKIP_VISION=1; shift ;;
    --skip-v07) SKIP_V07=1; shift ;;
    --skip-compatibility) SKIP_COMPATIBILITY=1; shift ;;
    --skip-texture-bake) SKIP_TEXTURE_BAKE=1; shift ;;
    --retention-policy)
      [[ $# -ge 2 ]] || { echo "--retention-policy requires a value" >&2; exit 2; }
      RETENTION_POLICY="$2"; shift 2 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done
[[ "$DOCTOR_MODE" == "cli" || "$DOCTOR_MODE" == "host_authoring" ]] || {
  echo "--doctor-mode must be cli or host_authoring" >&2; exit 2;
}
[[ "$RETENTION_POLICY" == "compact-success" || "$RETENTION_POLICY" == "preserve" ]] || {
  echo "--retention-policy must be compact-success or preserve" >&2
  exit 2
}

if [[ "$SKIP_VISION" -eq 1 ]]; then
  uv sync --frozen --extra dev
else
  uv sync --frozen --extra dev --extra vision
fi

# Keep nested fixtures below a short repository-local path on every platform.
PYTEST_STAMP="$(date -u +%H%M%S)"
PYTEST_ROOT_RELATIVE=".t/v8p-$PYTEST_STAMP-$$"
PYTEST_ROOT="$PWD/$PYTEST_ROOT_RELATIVE"
mkdir -p "$PYTEST_ROOT"
uv run pytest --basetemp "$PYTEST_ROOT"
uv run ruff check .
uv run cbm doctor --mode "$DOCTOR_MODE"

if [[ "$SKIP_V07" -eq 0 ]]; then
  V07_ARGS=(--doctor-mode "$DOCTOR_MODE")
  [[ "$SKIP_VISION" -eq 1 ]] && V07_ARGS+=(--skip-vision)
  [[ "$SKIP_COMPATIBILITY" -eq 1 ]] && V07_ARGS+=(--skip-compatibility)
  [[ "$SKIP_TEXTURE_BAKE" -eq 1 ]] && V07_ARGS+=(--skip-texture-bake)
  V07_ARGS+=(--retention-policy "$RETENTION_POLICY")
  ./scripts/run_v07_gates.sh "${V07_ARGS[@]}"
fi

PREVIOUS_WORKSPACE="${CBM_WORKSPACE_ROOT-}"
RUN_STAMP="$(date -u +%H%M%S)-$$"
SMOKE_ROOT="$PWD/reports/v08_smoke/$RUN_STAMP"
SMOKE_WORKSPACE="$SMOKE_ROOT/workspaces"
mkdir -p "$SMOKE_WORKSPACE"
export CBM_WORKSPACE_ROOT="$SMOKE_WORKSPACE"

# Restores the caller workspace while preserving isolated smoke evidence.
restore_workspace() {
  if [[ -n "$PREVIOUS_WORKSPACE" ]]; then
    export CBM_WORKSPACE_ROOT="$PREVIOUS_WORKSPACE"
  else
    unset CBM_WORKSPACE_ROOT
  fi
}
trap restore_workspace EXIT

uv run cbm import-example geometry_showcase
uv run cbm build geometry_showcase
uv run cbm render geometry_showcase
REFERENCE="$SMOKE_WORKSPACE/geometry_showcase/renders/preview.png"
uv run cbm workflow-plan \
  --request "Create a 3D proxy model from this image." \
  --job-id v08_proxy_smoke --reference-path "$REFERENCE"
LATEST_PATH="$SMOKE_WORKSPACE/v08_proxy_smoke/workflows/latest.json"
WORKFLOW_ID="$(uv run python -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["workflow_id"])' "$LATEST_PATH")"
uv run cbm workflow-resume v08_proxy_smoke "$WORKFLOW_ID" --max-host-steps 1
uv run cbm workflow-status v08_proxy_smoke --workflow-id "$WORKFLOW_ID"
STATE_PATH="$SMOKE_WORKSPACE/v08_proxy_smoke/workflows/$WORKFLOW_ID/state.json"
uv run python -c 'import json,sys; p=json.load(open(sys.argv[1], encoding="utf-8")); assert p["status"] == "waiting_for_agent" and p["current_step_id"] == "geometry.modeling_plan"' "$STATE_PATH"

uv run cbm workflow-plan \
  --request "Create a static exterior background preview." \
  --job-id v08_background_preview_smoke --reference-path "$REFERENCE" \
  --execution-policy background_exterior --delivery-scope preview_only
BACKGROUND_PREVIEW_LATEST="$SMOKE_WORKSPACE/v08_background_preview_smoke/workflows/latest.json"
BACKGROUND_PREVIEW_WORKFLOW_ID="$(uv run python -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["workflow_id"])' "$BACKGROUND_PREVIEW_LATEST")"
BACKGROUND_PREVIEW_PLAN="$SMOKE_WORKSPACE/v08_background_preview_smoke/workflows/$BACKGROUND_PREVIEW_WORKFLOW_ID/plan.json"
BACKGROUND_PREVIEW_REQUEST="$SMOKE_WORKSPACE/v08_background_preview_smoke/workflows/$BACKGROUND_PREVIEW_WORKFLOW_ID/request.json"
uv run python -c 'import json,sys; p=json.load(open(sys.argv[1], encoding="utf-8")); r=json.load(open(sys.argv[2], encoding="utf-8")); q=[x for x in p["steps"] if x["step_id"]=="qa.run"]; t=next(x for x in p["steps"] if x["step_id"]==p["terminal_step_id"]); ids={x["step_id"] for x in p["steps"]}; assert p["execution_policy"]=="background_exterior" and p["delivery_scope"]=="preview_only"; assert p["fast_quality_policy"]=="review_delivery_v2" and r["fast_quality_policy"]=="review_delivery_v2"; assert r["budgets"]["max_qa_iterations"]==1 and r["budgets"]["max_pre_qa_fit_attempts"]==2 and r["budgets"]["max_texture_resolution"]<=512 and r["budgets"]["external_provider_budget"]==0; assert len(q)==1 and q[0]["parameters"]["include_generated_target"] is False and q[0]["parameters"]["run_id"]; assert {"background.fit","background.eligibility"} <= ids; assert t["parameters"]["qa_run_id"]!="latest"; assert not [x for x in p["steps"] if "approval" in x["execution_mode"]]; assert not [x for x in p["steps"] if x["phase"]=="portable"]' "$BACKGROUND_PREVIEW_PLAN" "$BACKGROUND_PREVIEW_REQUEST"

uv run cbm workflow-plan \
  --request "Create a static exterior background FBX package." \
  --job-id v08_background_package_smoke --reference-path "$REFERENCE" \
  --execution-policy background_exterior --delivery-scope portable_package \
  --profile fbx_interchange --destination engine_neutral
BACKGROUND_PACKAGE_LATEST="$SMOKE_WORKSPACE/v08_background_package_smoke/workflows/latest.json"
BACKGROUND_PACKAGE_WORKFLOW_ID="$(uv run python -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["workflow_id"])' "$BACKGROUND_PACKAGE_LATEST")"
BACKGROUND_PACKAGE_PLAN="$SMOKE_WORKSPACE/v08_background_package_smoke/workflows/$BACKGROUND_PACKAGE_WORKFLOW_ID/plan.json"
uv run python -c 'import json,sys; p=json.load(open(sys.argv[1], encoding="utf-8")); generic=[x for x in p["steps"] if x["execution_mode"]=="approval"]; specialized=[x for x in p["steps"] if x["execution_mode"]=="specialized_approval"]; ids={x["step_id"] for x in p["steps"]}; steps={x["step_id"]:x for x in p["steps"]}; t=next(x for x in p["steps"] if x["step_id"]==p["terminal_step_id"]); assert p["execution_policy"]=="background_exterior" and p["delivery_scope"]=="portable_package" and p["fast_quality_policy"]=="review_delivery_v2"; assert not generic and len(specialized)==1 and specialized[0]["approval_gate"]=="optimization_plan"; assert {"background.fit","background.eligibility"} <= ids and "portable.final_approval" not in ids; assert steps["portable.plan"]["parameters"]["source_quality_path"]==steps["background.eligibility"]["parameters"]["output_path"]; assert t["parameters"]["qa_run_id"]!="latest" and t["parameters"]["optimization_run_id"]!="latest" and t["parameters"]["package_id"]!="latest"' "$BACKGROUND_PACKAGE_PLAN"

uv run python scripts/run_v08_fast_smoke.py \
  --job-id v8fast \
  --reference "$REFERENCE" \
  --scene-spec "$PWD/examples/geometry_showcase/scene_spec.seed.json" \
  --profile fbx_interchange

uv run cbm workflow-plan \
  --request "Prepare an FBX package for Unity." \
  --job-id geometry_showcase --intent portable_package \
  --profile fbx_interchange --destination unity \
  --include-destination-handoff
PORTABLE_LATEST="$SMOKE_WORKSPACE/geometry_showcase/workflows/latest.json"
PORTABLE_WORKFLOW_ID="$(uv run python -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["workflow_id"])' "$PORTABLE_LATEST")"
PORTABLE_PLAN="$SMOKE_WORKSPACE/geometry_showcase/workflows/$PORTABLE_WORKFLOW_ID/plan.json"
uv run python -c 'import json,sys; p=json.load(open(sys.argv[1], encoding="utf-8")); s={x["step_id"]:x for x in p["steps"]}; assert p["destination"]["status"] == "unsupported" and p["destination"]["terminal_boundary"] == "portable_package" and p["terminal_step_id"] == "destination.handoff"; assert s["destination.handoff"]["depends_on"] == ["portable.final_approval"]' "$PORTABLE_PLAN"

uv run python scripts/finalize_gate_run.py \
  --run-id "v08-gate-$PYTEST_STAMP-$$" --gate-id v08 \
  --run-root "$PYTEST_ROOT_RELATIVE" --retention-policy "$RETENTION_POLICY" \
  --started-at "$GATE_STARTED_AT"

echo "V0.8 isolated orchestration gates completed: $SMOKE_ROOT"
