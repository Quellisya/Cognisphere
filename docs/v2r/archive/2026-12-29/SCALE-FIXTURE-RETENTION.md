# Synthetic scale fixture retention

The historical R17G failed capture and R17I managed 100,000-item successful capture/publication use generated synthetic fixtures, not real user data. See the archive README for exact outcomes and limitations.

For storage reclamation, the generated raw Markdown input and transient staging databases may be discarded after preserving the reproducible seed/input descriptions, reports, resource and process evidence, original/final per-row manifests, and R17I's independently verified published managed store. This is a retention decision, not a new performance run. Once a transient database is removed its exact historical bytes cannot be recovered from a hash alone.

Retained/recovery references:
- R17I original source-expectations manifest SHA-256: `e101f38195b764f60598b23620b66e9f9fba39053536b560ccc186fabbd99caa`
- R17I final-source per-row manifest: `eb37a32412c97e4e956aa4e4b4e0c0542cf8d2f8790b8ac2bbef4a5c7ccc8209`
- Reconciled rows: `9863d596e19dabf2690071ad8b02bed09f549570b6c1537c26b06e2a6f95b2f0`
- Publication receipt: `f924c59ae4da7ad53188e4aa33bdecf37c20639fb122b2ca76955c4d5de1090a`
- R17G failed unsealed stage database (342,478,848 bytes): `411b0af73661beae0389e89f49b8ea7bdf26e4115f2ff63aed0579554f60d0c3`
- R17I transient stage database (462,483,456 bytes): `d8fbff98ea654c70ff8ee8ad1c4c9621d9d3047d17b92d9c90ae441cab732df1`

Pre-cleanup R17I fixture check: all 100,000 source paths and expected sizes matched the retained final manifests; 98 sampled files matched their raw SHA-256. The final published managed store remains retained. No personal data or formal learning changes are part of this cleanup.
