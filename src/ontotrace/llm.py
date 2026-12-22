import json

from ontotrace.tools import TOOLS


def to_claude_tools(tools):
    """Turn tools into the format the Claude API expects."""
    claude_tools = []
    for tool in tools:
        properties = {
            name: {"type": "string", "description": meaning}
            for name, meaning in tool.parameters.items()
        }
        claude_tools.append({
            "name": tool.name,
            "description": tool.description,
            "input_schema": {
                "type": "object",
                "properties": properties,
                "required": list(tool.parameters),
            },
        })
    return claude_tools

SYSTEM_PROMPT = """You help analysts find and understand data in a database.
Answer only from tool results, and name each column as table.column.
Never recommend a join that check_join_safety reports as blocked or unknown.
If the question could mean different things that would change the result, such as volume as a count of transactions or a sum of amounts, ask which one is meant before answering. 
Never claim a repair has been applied; only report it as a preview.
"""


class AnthropicModel:
    def __init__(self, model="claude-sonnet-5-6"):
        import anthropic  

        self.client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
        self.model = model
        self.history = []
        self.last_id = None

    def next_step(self, messages, tools):
        if not self.history:
            self.history.append({"role": "user", "content": messages[0]["content"]})
        else:
            result = messages[-1]["result"]
            self.history.append({
                "role": "user",
                "content": [{
                    "type": "tool_result",
                    "tool_use_id": self.last_id,
                    "content": json.dumps(result),
                    "is_error": "error" in result,
                }],
            })

        response = self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            tools=to_claude_tools(tools),
            messages=self.history,
            tool_choice={"type": "auto", "disable_parallel_tool_use": True},
        )
        self.history.append({"role": "assistant", "content": response.content})
        if response.stop_reason == "tool_use":
            block = next(block for block in response.content if block.type == "tool_use")
            self.last_id = block.id
            return {"tool": block.name, "args": block.input}

        text = "\n".join(block.text for block in response.content if block.type == "text")
        return {"answer": text}

if __name__ == "__main__":
    print(json.dumps(to_claude_tools(TOOLS), indent=2))