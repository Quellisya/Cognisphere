# Recovering redundant historical artifacts

The historical evidence tree in commit `27028d0234cf7ae951432bf5ec62e4f556771c3a` was already available in this public repository before the 2026-12-29 archival branch.

On 2026-12-29, 4,094 regular files in an obsolete CLI-runtime evidence copy were checked against the exact Git blob object IDs in that commit and deleted locally only on exact content match. 128 unmatched or unique files were left intact. No production source, active working tree, Git objects or primary evidence were removed by this operation. Actual recovered disk space was 2,793,328,640 bytes.

The controlled local recovery manifest records all removed relative paths, blob IDs and sizes. Its SHA-256 is `efe2f2f7c8e58e8f6c9fcc521572caa45a6c06541180c3c1fcde6a37488c51bc`. If required, the original bytes of each matching file can be retrieved from its path in [the exact historical evidence tree](https://github.com/Quellisya/Cognisphere/tree/27028d0234cf7ae951432bf5ec62e4f556771c3a/docs/v2r/evidence). The unique/unmatched local files and latest runnable candidate remain outside this public summary.

This archival note is not a new product acceptance or permission to remove unique user or project files.
