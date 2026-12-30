"""Trusted release policy for JR101 labels.

The normal launcher clears inherited environment variables. This policy is
compiled into the candidate, independent of ambient COGNISPHERE_TAG_* values
or any browser request. Public labels still require explicit consent,
permissions, fresh preview and confirmation. A reviewed rollback build may
set public_transfer=False; private CRUD remains available, so existing
labels never become inaccessible or block deletion permanently.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class TagReleasePolicy:
    public_transfer: bool

    @property
    def private_tags(self):
        # Durable private authority must stay available after creating/importing
        # labels, including during an emergency public-transfer rollback.
        return True

    @property
    def public_export(self):
        return self.public_transfer

    @property
    def public_import(self):
        return self.public_transfer

    def session_features(self):
        return {"celestialTags": 1, **(
            {"publicTagExport": 1, "publicTagImport": 1}
            if self.public_transfer else {})}


# R15 independent candidate only; never toggled by external input at runtime.
RELEASE = TagReleasePolicy(public_transfer=True)
