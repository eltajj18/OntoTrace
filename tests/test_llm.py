import json
from types import SimpleNamespace

from ontotrace.llm import AnthropicModel, to_claude_tools
from ontotrace.tools import Tool


def echo(context, args):
    return {"echo": args["text"]}


ECHO = Tool("echo", "Repeat the given text.", {"text": "Text to repeat."}, echo)


def text(value):
    return SimpleNamespace(type="text", text=value)


def tool_use(block_id, name, args):
    return SimpleNamespace(type="tool_use", id=block_id, name=name, input=args)


class FakeMessages:
    """Stands in for client.messages, so no API key or network is needed."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def create(self, **request):
        # Copy the history now, because the adapter keeps appending to the same list
        self.requests.append({**request, "messages": list(request["messages"])})
        return self.responses.pop(0)


def fake_model(*responses):
    model = AnthropicModel.__new__(AnthropicModel)  # skip __init__, which needs the real client
    model.client = SimpleNamespace(messages=FakeMessages(responses))
    model.model = "test-model"
    model.history = []
    model.last_id = None
    return model


def test_tools_are_converted_to_claude_format():
    assert to_claude_tools([ECHO]) == [
        {
            "name": "echo",
            "description": "Repeat the given text.",
            "input_schema": {
                "type": "object",
                "properties": {"text": {"type": "string", "description": "Text to repeat."}},
                "required": ["text"],
            },
        }
    ]


def test_tool_request_becomes_a_tool_step():
    model = fake_model(
        SimpleNamespace(stop_reason="tool_use", content=[text("Checking."), tool_use("toolu_1", "echo", {"text": "hi"})])
    )

    step = model.next_step([{"role": "user", "content": "Say hi"}], [ECHO])

    assert step == {"tool": "echo", "args": {"text": "hi"}}
    request = model.client.messages.requests[0]
    assert request["messages"] == [{"role": "user", "content": "Say hi"}]
    assert request["tool_choice"] == {"type": "auto", "disable_parallel_tool_use": True}


def test_tool_result_is_sent_back_with_the_matching_id():
    model = fake_model(
        SimpleNamespace(stop_reason="tool_use", content=[tool_use("toolu_7", "echo", {"text": "hi"})]),
        SimpleNamespace(stop_reason="end_turn", content=[text("Done.")]),
    )

    messages = [{"role": "user", "content": "Say hi"}]
    model.next_step(messages, [ECHO])
    messages.append({"role": "tool", "name": "echo", "result": {"echo": "hi"}})
    step = model.next_step(messages, [ECHO])

    assert step == {"answer": "Done."}
    sent = model.client.messages.requests[1]["messages"][-1]
    assert sent == {
        "role": "user",
        "content": [
            {"type": "tool_result", "tool_use_id": "toolu_7", "content": json.dumps({"echo": "hi"}), "is_error": False}
        ],
    }


def test_tool_errors_are_flagged():
    model = fake_model(
        SimpleNamespace(stop_reason="tool_use", content=[tool_use("toolu_1", "echo", {})]),
        SimpleNamespace(stop_reason="end_turn", content=[text("Sorry.")]),
    )
    messages = [{"role": "user", "content": "Q"}]
    model.next_step(messages, [ECHO])
    messages.append({"role": "tool", "name": "echo", "result": {"error": "Missing argument 'text'."}})

    model.next_step(messages, [ECHO])

    assert model.client.messages.requests[1]["messages"][-1]["content"][0]["is_error"] is True


def test_several_text_blocks_are_joined_into_one_answer():
    model = fake_model(SimpleNamespace(stop_reason="end_turn", content=[text("First."), text("Second.")]))

    assert model.next_step([{"role": "user", "content": "Q"}], [ECHO]) == {"answer": "First.\nSecond."}
