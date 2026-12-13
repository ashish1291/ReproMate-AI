
import json
import re

from dotenv import load_dotenv
from adaption import Adaption

load_dotenv()

# Adaption client
client = Adaption(timeout=180.0, max_retries=1)

ALLOWED_ACTIONS = {
    "navigate",
    "click",
    "fill",
    "check_text",
    "check_element",
    "check_title",
}

MAX_ACTIONS = 10

VERIFICATION_ACTIONS = {"check_text", "check_title"}


def generate_test_plan(website_url, workflow_instructions, expected_result):

    prompt = f"""
Create a short browser test plan.

Website URL: {website_url}
User workflow: {workflow_instructions}
Expected result: {expected_result}

Return ONLY a valid JSON array.
No explanation, markdown, reasoning or comments.

Allowed action formats:

{{"type": "navigate", "url": "{website_url}"}}
{{"type": "fill", "selector": "#email", "value": "test@example.com"}}
{{"type": "click", "selector": "#loginButton"}}
{{"type": "check_text", "selector": "body", "expected_text": "Expected text"}}
{{"type": "check_element", "selector": "#email"}}
{{"type": "check_title", "expected_title": "Login"}}

Rules:
1. First action must navigate to the exact supplied URL.
2. Follow the user's workflow in order.
3. Use only allowed action types.
4. Use valid CSS selectors.
5. Verify the expected result using check_text or check_title.
6. Maximum 8 actions.
7. Do not invent extra navigation URLs.
8. The final action MUST be check_text or check_title.
9. Do not add any action after the final verification.
10. Do not add unnecessary check_element actions.
11. Return only the JSON array.
"""

    try:
        response = client.responses.create(
            model="qwen3.5-397b",
            input=prompt,
            max_output_tokens=6000,
            temperature=0.1
        )

    except Exception as error:
        raise RuntimeError(
            f"Adaption API request failed: {error}"
        ) from error

    if getattr(response, "status", None) != "completed":
        details = getattr(response, "incomplete_details", None)
        reason = getattr(details, "reason", None)

        raise RuntimeError(
            f"AI test plan was not completed. "
            f"Status: {getattr(response, 'status', 'unknown')}. "
            f"Reason: {reason}."
        )

    result = (getattr(response, "output_text", None) or "").strip()

    if not result:
        raise RuntimeError("Adaption returned an empty test plan.")

    result = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        result,
        flags=re.IGNORECASE
    ).strip()

    start = result.find("[")
    end = result.rfind("]")

    if start == -1 or end == -1 or end < start:
        raise ValueError(
            f"AI did not return a valid JSON array. Response: {result}"
        )

    result = result[start:end + 1]

    try:
        actions = json.loads(result)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"AI returned invalid JSON: {error}"
        ) from error

    if not isinstance(actions, list) or not actions:
        raise ValueError("AI test plan must be a non-empty JSON array.")

    if len(actions) > MAX_ACTIONS:
        raise ValueError(
            f"AI generated too many actions. Maximum: {MAX_ACTIONS}."
        )

    # Validate action structure and types.
    for index, action in enumerate(actions):

        if not isinstance(action, dict):
            raise ValueError(
                f"Action {index + 1} must be a JSON object."
            )

        action_type = action.get("type")

        if action_type not in ALLOWED_ACTIONS:
            raise ValueError(
                f"Unsupported action type in step {index + 1}: "
                f"{action_type}"
            )

        if action_type == "navigate":

            if action.get("url") != website_url:
                raise ValueError(
                    "Navigation must use the exact supplied website URL."
                )

        elif action_type in {"click", "check_element"}:

            if not isinstance(action.get("selector"), str) or not action["selector"].strip():
                raise ValueError(
                    f"Step {index + 1} requires a valid selector."
                )

        elif action_type == "fill":

            if not isinstance(action.get("selector"), str) or not action["selector"].strip():
                raise ValueError(
                    f"Step {index + 1} requires a valid selector."
                )

            if not isinstance(action.get("value"), str):
                raise ValueError(
                    f"Step {index + 1} requires a string value."
                )

        elif action_type == "check_text":

            if not isinstance(action.get("selector"), str) or not action["selector"].strip():
                raise ValueError(
                    f"Step {index + 1} requires a valid selector."
                )

            if not isinstance(action.get("expected_text"), str) or not action["expected_text"].strip():
                raise ValueError(
                    f"Step {index + 1} requires expected_text."
                )

        elif action_type == "check_title":

            if not isinstance(action.get("expected_title"), str) or not action["expected_title"].strip():
                raise ValueError(
                    f"Step {index + 1} requires expected_title."
                )

    # First action must be navigation.
    if actions[0].get("type") != "navigate":
        raise ValueError(
            "The first browser action must be navigate."
        )

    if actions[0].get("url") != website_url:
        raise ValueError(
            "The first navigation URL does not match the supplied URL."
        )

    # Remove unnecessary actions after the final verification.
    verification_indexes = [
        i for i, action in enumerate(actions)
        if action.get("type") in VERIFICATION_ACTIONS
    ]

    if not verification_indexes:
        raise ValueError(
            "Test plan must contain check_text or check_title."
        )

    last_verification = max(verification_indexes)

    if last_verification != len(actions) - 1:
        print(
            "Removing unnecessary actions after final verification."
        )
        actions = actions[:last_verification + 1]

    # Require verification after the last interaction.
    interaction_indexes = [
        i for i, action in enumerate(actions)
        if action.get("type") in {"click", "fill"}
    ]

    verification_indexes = [
        i for i, action in enumerate(actions)
        if action.get("type") in VERIFICATION_ACTIONS
    ]

    if interaction_indexes:
        last_interaction = max(interaction_indexes)

        if not any(i > last_interaction for i in verification_indexes):
            raise ValueError(
                "Test plan must verify the expected result after interaction."
            )

    # Final safety check.
    if actions[-1].get("type") not in VERIFICATION_ACTIONS:
        raise ValueError(
            "The final action must verify the expected result."
        )

    print("GENERATED TEST PLAN:", actions)

    return actions
