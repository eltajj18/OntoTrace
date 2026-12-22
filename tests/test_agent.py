import pytest

from ontotrace import agent
from ontotrace.agent import ScriptedModel, available_tools, run_agent
from ontotrace.tools import Context, Tool


def count_words(context, args):
    return {"words": len(args["text"].split())}


def read_notes(context, args):
    return {"notes": context.notes_path}


@pytest.fixture(autouse=True)
def fake_tools(monkeypatch):
    # The loop is tested with tiny made-up tools, so no database is needed
    count = Tool("count_words", "Count the words in some text.", {"text": "The text."}, count_words)
    notes = Tool("read_notes", "Needs a notes file.", {}, read_notes, requires="notes_path")
    monkeypatch.setattr(agent, "TOOLS", [count, notes])


class RecordingModel(ScriptedModel):
    """A scripted model that also remembers what the loop showed it."""

    def __init__(self, steps):
        super().__init__(steps)
        self.seen = []

    def next_step(self, messages, tools):
        self.seen.append([dict(message) for message in messages])
        return super().next_step(messages, tools)


def test_answer_without_tools():
    assert run_agent("Hi?", ScriptedModel([{"answer": "Hello."}]), context=None) == "Hello."


def test_tool_result_is_shown_to_the_model_before_it_answers():
    model = RecordingModel([{"tool": "count_words", "args": {"text": "one two three"}}, {"answer": "Three."}])

    assert run_agent("How many words?", model, context=None) == "Three."
    assert model.seen[0] == [{"role": "user", "content": "How many words?"}]
    assert model.seen[1][-1] == {"role": "tool", "name": "count_words", "result": {"words": 3}}


@pytest.mark.parametrize(
    ("step", "message"),
    [
        ({"tool": "delete_everything", "args": {}}, "Unknown tool 'delete_everything'"),
        ({"tool": "count_words", "args": {}}, "Missing argument 'text'"),
        ({"tool": "count_words"}, "Missing argument 'text'"),
    ],
)
def test_bad_tool_calls_become_errors_the_model_can_read(step, message):
    model = RecordingModel([step, {"answer": "Sorry."}])

    assert run_agent("Q", model, context=None) == "Sorry."
    assert message in model.seen[1][-1]["result"]["error"]


def test_stops_after_max_steps():
    model = ScriptedModel([{"tool": "count_words", "args": {"text": "again"}}] * 10)

    answer = run_agent("Loop forever", model, context=None, max_steps=3)

    assert answer == "Stopped after 3 steps without an answer."
    assert len(model.steps) == 7  # only three steps were used


def test_tools_that_need_a_missing_file_are_not_offered():
    with_notes = Context("x.db", notes_path="notes.toml")

    assert [t.name for t in available_tools(Context("x.db"))] == ["count_words"]
    assert [t.name for t in available_tools(with_notes)] == ["count_words", "read_notes"]


def test_a_tool_that_was_not_offered_cannot_be_called():
    model = RecordingModel([{"tool": "read_notes", "args": {}}, {"answer": "OK."}])

    run_agent("Q", model, context=Context("x.db"))

    assert "Unknown tool 'read_notes'" in model.seen[1][-1]["result"]["error"]


def test_other_tool_failures_become_errors():
    def broken(context, args):
        raise ValueError("bad input")

    agent.TOOLS.append(Tool("broken", "Always fails.", {}, broken))
    model = RecordingModel([{"tool": "broken", "args": {}}, {"answer": "OK."}])

    run_agent("Q", model, context=None)

    assert model.seen[1][-1]["result"] == {"error": "broken failed: ValueError: bad input"}
