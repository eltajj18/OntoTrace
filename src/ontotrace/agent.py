import json

from ontotrace.tools import TOOLS


class ScriptedModel:
    """A fake model that returns fixed steps, for tests and demos without an API key."""

    def __init__(self, steps):
        self.steps = list(steps)

    def next_step(self, messages, tools):
        return self.steps.pop(0)


def run_tool(name, args, context):
    tools = {tool.name: tool for tool in TOOLS}
    if name not in tools:
        return {"error": f"Unknown tool '{name}'. Available: {', '.join(tools)}."}
    try:
        return tools[name].run(context, args)
    except KeyError as e:
        return {"error": f"Missing argument {e} for {name}."}


def run_agent(question, model, context, max_steps=5):
    messages = [{"role": "user", "content": question}]

    for _ in range(max_steps):
        step = model.next_step(messages, TOOLS)

        if "answer" in step:
            return step["answer"]

        result = run_tool(step["tool"], step.get("args", {}), context)
        print(f"-> {step['tool']}({step.get('args', {})})")
        print(f"   {json.dumps(result)[:200]}")
        messages.append({"role": "tool", "name": step["tool"], "result": result})

    return f"Stopped after {max_steps} steps without an answer."