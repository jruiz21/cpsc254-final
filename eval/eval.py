#!/usr/bin/env python3
"""
W2Eat Eval Script
=====================
Tests the full 3-call pipeline: Parse → Generate → Judge (with retry loop).

Metric:
  accuracy = (# test cases where final output passes all 4 criteria) / (# test cases)

The 4 criteria:
  1. has_specific_name    — names a specific dish or restaurant
  2. addresses_craving    — explains why it matches the craving type
  3. addresses_budget     — mentions price or confirms it fits the budget
  4. addresses_hunger     — matches portion size to hunger level

Run:
  python eval/eval.py

Results saved to eval/results.json
"""

import os
import json
import time
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

MAX_ATTEMPTS = 3

HUNGER_LABELS = ['', 'barely hungry', 'a little hungry', 'moderately hungry', 'really hungry', 'absolutely starving']
MEAL_SIZE     = ['', 'snack', 'snack', 'light meal', 'full meal', 'feast']

# ── 10 labeled test cases ──────────────────────────────────────────────────
TEST_CASES = [
    {"id":  1, "input": {"location": "Fullerton, CA",   "craving": "spicy",                        "budget": 10, "hunger": 2}},
    {"id":  2, "input": {"location": "Fullerton, CA",   "craving": "sweet",                        "budget": 20, "hunger": 5}},
    {"id":  3, "input": {"location": "Los Angeles, CA", "craving": "salty",                        "budget":  5, "hunger": 1}},
    {"id":  4, "input": {"location": "Brea, CA",        "craving": "savory",                       "budget": 15, "hunger": 3}},
    {"id":  5, "input": {"location": "Anaheim, CA",     "craving": "hearty",                       "budget": 25, "hunger": 5}},
    {"id":  6, "input": {"location": "Irvine, CA",      "craving": "light",                        "budget": 12, "hunger": 2}},
    {"id":  7, "input": {"location": "Fullerton, CA",   "craving": "spicy snack",                  "budget":  3, "hunger": 1}},
    {"id":  8, "input": {"location": "Orange, CA",      "craving": "something sweet like boba",    "budget": 10, "hunger": 3}},
    {"id":  9, "input": {"location": "Long Beach, CA",  "craving": "savory breakfast food",        "budget": 18, "hunger": 4}},
    {"id": 10, "input": {"location": "Fullerton, CA",   "craving": "hearty comfort food",          "budget": 30, "hunger": 5}},
]


def call_openai(messages, max_tokens):
    res = client.chat.completions.create(
        model="gpt-4o-mini",
        max_tokens=max_tokens,
        messages=messages
    )
    return res.choices[0].message.content


def run_pipeline(inp):
    """
    Runs the full 3-call pipeline with retry loop.
    Returns (final_recommendation, final_scores, attempts_taken).
    """
    # ── Call 1: Parse inputs ──────────────────────────────────────────
    params_raw = call_openai([
        {
            "role": "system",
            "content": (
                "You are a food context analyzer. Convert user inputs to structured JSON only. "
                "Return exactly: {\"craving_type\":string,\"budget_usd\":number,\"hunger_level\":string,\"meal_size\":string,\"location\":string}. "
                "meal_size: hunger 1-2=snack, 3=light_meal, 4=full_meal, 5=feast. No markdown, no extra text."
            )
        },
        {
            "role": "user",
            "content": (
                f"Location: {inp['location']}, Craving: {inp['craving']}, "
                f"Budget: ${inp['budget']}, Hunger: {inp['hunger']}/5 ({HUNGER_LABELS[inp['hunger']]})"
            )
        }
    ], max_tokens=200)
    params = json.loads(params_raw)

    # ── Calls 2+3: Generate → Judge loop ─────────────────────────────
    feedback_note = ''
    attempt = 0

    while attempt < MAX_ATTEMPTS:
        attempt += 1

        # Call 2: Generate
        sys_prompt = (
            f"You are W2Eat, a bold opinionated food recommender. Rules:\n"
            f"1. Name a SPECIFIC dish or restaurant — never say 'try somewhere near you'\n"
            f"2. Explain why it matches craving: {params['craving_type']}\n"
            f"3. Mention price or confirm it fits ${params['budget_usd']} budget\n"
            f"4. Match portion to hunger {inp['hunger']}/5 ({MEAL_SIZE[inp['hunger']]})\n"
            f"5. Funny, direct, confident — 3-5 sentences max\n"
            f"6. End with a punchy one-liner"
        )
        if feedback_note:
            sys_prompt += f"\n\nPrevious attempt failed: {feedback_note}. Fix this."

        rec = call_openai([
            {"role": "system", "content": sys_prompt},
            {
                "role": "user",
                "content": (
                    f"Give food recommendation. Params: {json.dumps(params)}. "
                    f"User: craving {inp['craving']} in {inp['location']}, "
                    f"budget ${inp['budget']}, hunger {inp['hunger']}/5."
                )
            }
        ], max_tokens=350)

        # Call 3: Judge
        judge_raw = call_openai([
            {
                "role": "system",
                "content": (
                    "You are a strict food recommendation evaluator. Check all 4 criteria. "
                    "Return JSON only, no markdown: "
                    "{\"has_specific_name\":bool,\"addresses_craving\":bool,\"addresses_budget\":bool,"
                    "\"addresses_hunger\":bool,\"overall_pass\":bool,\"feedback\":string}. "
                    "overall_pass=true only if ALL four are true. feedback = what failed (empty if all pass)."
                )
            },
            {
                "role": "user",
                "content": (
                    f"User: location={inp['location']}, craving={inp['craving']}, "
                    f"budget=${inp['budget']}, hunger={inp['hunger']}/5 ({MEAL_SIZE[inp['hunger']]}).\n\n"
                    f"Recommendation:\n{rec}"
                )
            }
        ], max_tokens=250)

        scores = json.loads(judge_raw)

        if scores["overall_pass"] or attempt == MAX_ATTEMPTS:
            return rec, scores, attempt

        feedback_note = scores.get("feedback", "missing required fields")
        time.sleep(0.3)

    return rec, scores, attempt  # shouldn't reach here


def main():
    print("=" * 65)
    print("  W2Eat Eval — 3-call pipeline with quality control loop")
    print("  Metric: accuracy = passing outputs / total inputs")
    print("=" * 65)

    results = []
    passed = 0

    for tc in TEST_CASES:
        inp = tc["input"]
        print(f"\nTest {tc['id']:02d}: {inp['craving']:<30} | ${inp['budget']:<4} | hunger {inp['hunger']}/5 | {inp['location']}")

        try:
            rec, scores, attempts = run_pipeline(inp)

            status = "PASS" if scores["overall_pass"] else "FAIL"
            if scores["overall_pass"]:
                passed += 1

            print(f"  [{status}] attempts={attempts} | "
                  f"name={scores['has_specific_name']} "
                  f"craving={scores['addresses_craving']} "
                  f"budget={scores['addresses_budget']} "
                  f"hunger={scores['addresses_hunger']}")
            print(f"  → {rec[:110]}...")

            results.append({
                "test_id":  tc["id"],
                "input":    inp,
                "output":   rec,
                "attempts": attempts,
                "scores":   scores,
                "passed":   scores["overall_pass"]
            })

        except Exception as e:
            print(f"  [ERROR] {e}")
            results.append({"test_id": tc["id"], "input": inp, "error": str(e), "passed": False})

        time.sleep(0.5)

    accuracy = passed / len(TEST_CASES)
    print("\n" + "=" * 65)
    print(f"  Results : {passed}/{len(TEST_CASES)} passed")
    print(f"  Accuracy: {accuracy:.2f}")
    print("=" * 65)

    out = {
        "accuracy": accuracy,
        "passed":   passed,
        "total":    len(TEST_CASES),
        "results":  results
    }
    with open("results.json", "w") as f:
        json.dump(out, f, indent=2)
    print("  Saved → eval/results.json")


if __name__ == "__main__":
    main()