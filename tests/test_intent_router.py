from jonathan.core.intent_router import IntentParseError, IntentRouter


class FakeLLM:
    def __init__(self, response):
        self.response = response

    def complete_json(self, *, system_prompt, user_prompt):
        return self.response


def test_parses_natural_language_open_intent():
    router = IntentRouter(FakeLLM(
        '{"intent":"open","target":"gmail","question":null,"explanation":null}'
    ))
    intent = router.parse("Could you take me to my inbox?")
    assert intent.name == "open"
    assert intent.target == "gmail"


def test_parses_account_switch_intent_without_claiming_execution():
    router = IntentRouter(FakeLLM(
        '{"intent":"switch_account","target":null,"question":"Which account?","explanation":null}'
    ))
    intent = router.parse("I need to switch to my personal account")
    assert intent.name == "switch_account"
    assert intent.question == "Which account?"


def test_rejects_unknown_intent():
    router = IntentRouter(FakeLLM('{"intent":"run_shell","target":"whoami"}'))
    try:
        router.parse("do something")
    except IntentParseError:
        pass
    else:
        raise AssertionError("Unknown model intents must be rejected")
