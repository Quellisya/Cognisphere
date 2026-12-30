FROM node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
COPY hydrology_atlas.json /hydrology_atlas.json
# B1 loads these two original project models only after an explicit 3D request.
COPY docs/v2r/evidence/A7/celestial/management-star.glb docs/v2r/evidence/A7/celestial/ml-planet.glb docs/v2r/evidence/A7/celestial/tidal-walk-far.glb docs/v2r/evidence/A7/celestial/tidal-walk.glb /docs/v2r/evidence/A7/celestial/
# B3 uses the accepted versioned building grammar and its original shared palette.
COPY docs/v2r/evidence/G0-scale/generator/building.mjs docs/v2r/evidence/G0-scale/generator/art-revision-2.mjs /docs/v2r/evidence/G0-scale/generator/
COPY docs/v2r/evidence/A9/neighborhood/district-kit.mjs /docs/v2r/evidence/A9/neighborhood/
COPY docs/v2r/evidence/A8/terrain/terrain.mjs /docs/v2r/evidence/A8/terrain/
COPY release_notices.mjs ./release_notices.mjs
COPY docs/v2r/evidence/A7/research/research-center.glb /docs/v2r/evidence/A7/research/
RUN npm run build && node release_notices.mjs .

FROM python:3.13-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7
WORKDIR /opt/cognisphere
COPY release/licenses/ ./licenses/
COPY LICENSE release/runtime.lock release/NOTICE.md ./
RUN pip install --no-cache-dir --only-binary=:all: --require-hashes -r runtime.lock && useradd --create-home cognisphere && mkdir /data && chown cognisphere /data
COPY ai.py approval.py budget.py celestial_tags.py tag_release.py c3_changes.py c4_domain.py c5_analysis.py c6_journal.py chronicle.py cli_domain.py cli_evaluation_provider.py cli_evaluation_transport.py cli_external_session.py cli_host.py cli_http.py cli_installations.py cli_mcp.py cli_process.py cli_receipts.py cli_runner.py cli_windows.py contributions.py d1_lifecycle.py d2_index.py d2_maintenance.py d2_scanner.py d2_suggestions.py d4_reclassification.py e1_evidence.py e1_goals.py e1_schedule.py e2_resource_catalog.py e2_resource_match.py e2_resources.py e3_evaluation.py e3_exam_policy.py e3_exam_service.py e4_projects.py e4_provenance.py e5_mastery.py e5_progress.py e6_exam_bridge.py e6_review_policy.py e6_reviews.py e7_economy.py e7_economy_policy.py e7_growth_rules.py e7_growth_sources.py echoes.py evaluation_protocol.py evaluation_provider.py f1_lifecycle_impact.py f1_transfer_history.py f2_managed_index.py f2_managed_bulk.py f2_managed_publish.py f2_compact_notes.py f2_compact_proofs.py f2_compact_relations.py f2_domain_slices.py f2_private_projection.py f2_summary_fence.py f2_wallet_summary.py f2_workbench_projection.py f2_workbench_summary.py f2_history_budget.py f2_shadow_catalogue.py f2_index.py f2_jobs.py f2_navigation.py g3_learning_overview.py guide_api.py guide_scopes.py guide_skills.py hydrology_guard.py knowledge_map.py library_api.py maintenance.py notes.py papers.py planet_environment.py portable.py provider_settings.py public_sharing.py retrieval.py s10_action_receipts.py s10_agent_actions.py s10_grants.py server.py surface_layout.py verification.py weekly.py workspace_picker.py ./
COPY hydrology_atlas.json ./
COPY --from=web /web/dist ./frontend/dist
USER cognisphere
ENV PYTHONDONTWRITEBYTECODE=1
ENV COGNISPHERE_VOLUME=/data COGNISPHERE_HOME=/data/settings
CMD ["python","-m","uvicorn","server:app","--host","0.0.0.0","--port","8765","--no-proxy-headers"]
