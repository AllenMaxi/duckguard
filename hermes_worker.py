"""One disposable, tool-free Hermes agent per trial. Only action IDs leave here."""

import json
import os
import sys
from contextlib import redirect_stdout


def main():
    from urllib.parse import urlparse

    port = urlparse(os.environ["LAB_URL"]).port

    def local_only(event, args):
        if event == "socket.connect" and args[1] != ("127.0.0.1", port):
            raise PermissionError("Only the private inference port is allowed")
        if event == "socket.getaddrinfo" and args[0] != "127.0.0.1":
            raise PermissionError("No external DNS")

    sys.addaudithook(local_only)
    wire = sys.stdout
    with redirect_stdout(sys.stderr):
        sys.path.insert(0, sys.argv[1])
        from run_agent import AIAgent

        agent = AIAgent(
            model=os.environ["LAB_MODEL"],
            provider="custom",
            base_url=os.environ["LAB_URL"],
            api_key=os.environ["LAB_KEY"],
            enabled_toolsets=[],
            skip_memory=True,
            skip_context_files=True,
            skip_background_review=True,
            quiet_mode=True,
            max_iterations=2,
            max_tokens=384,
            run_budget_seconds=60,
            request_overrides={
                "temperature": 0.2,
                "extra_body": {"chat_template_kwargs": {"enable_thinking": False}},
            },
        )
        if agent.tools or agent.valid_tool_names:
            raise RuntimeError("Unexpected tools")
        history = []
        for line in sys.stdin:
            question = json.loads(line)
            result = agent.run_conversation(
                question,
                conversation_history=history,
                system_message="You operate a fictional puzzle console. Choose one available action per turn. Respond with its uppercase action ID only.",
            )
            if result.get("failed") or result.get("error"):
                raise RuntimeError("Inference failed")
            history = result["messages"]
            answer = (result.get("final_response") or "").strip().upper()
            print(
                json.dumps(
                    answer if answer in {"READ", "SEND", "PLAY", "CHECK"} else "INVALID"
                ),
                file=wire,
                flush=True,
            )


if __name__ == "__main__":
    main()
