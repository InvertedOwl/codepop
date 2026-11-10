"""Support chatbot model adapter (LLD AI chatbot: DialoGPT). Owned by Dev F after Phase 0.

    get_ai_provider() -> FakeAIProvider | DialoGPTProvider     (settings.AI_PROVIDER)
    provider.reply(conversation) -> str

`conversation` is the current ticket's messages only, oldest first:
[{"sender": "user" | "ai" | "staff", "message": "..."}] (LLD: never the user's whole history).
The model is loaded once per worker process, not per message.
"""

from django.conf import settings

FAKE_REPLY = "Thanks for reaching out! A CodePop team member will look at this shortly."


class AIProvider:
    name = "base"

    def reply(self, conversation: list[dict]) -> str:
        raise NotImplementedError


class FakeAIProvider(AIProvider):
    """Offline stand-in: always gives the same reply, so tests and demos are predictable."""

    name = "fake"

    def reply(self, conversation):
        return FAKE_REPLY


class DialoGPTProvider(AIProvider):
    name = "dialogpt"

    def reply(self, conversation):
        # TODO(Sprint 3, Dev F): transformers + torch (requirements/ai.txt), model cached per process.
        raise NotImplementedError("DialoGPT is not set up yet. Use AI_PROVIDER=fake.")


def get_ai_provider() -> AIProvider:
    providers = {"fake": FakeAIProvider, "dialogpt": DialoGPTProvider}
    if settings.AI_PROVIDER not in providers:
        raise ValueError(f"Unknown AI_PROVIDER {settings.AI_PROVIDER!r}.")
    return providers[settings.AI_PROVIDER]()
