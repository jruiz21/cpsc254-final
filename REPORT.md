# W2Eat — REPORT.md

## 1. What & Why

W2Eat is an AI powered food recommendation web app for college students/people that are indecisive when trying to figure out what to eat. The target user is someone like me, who gets out of class at 10pm hungry, but not sure how hungry, a vague craving, and a limited budget with too many options. W2Eat takes in four inputs, which is a location, craving type, budget, and hunger on a scale of 1 to 5. With these inputs it returns a specific food recommendation that will suit your needs.

The hard part  of this application was getting the AI to actually be useful, rather than vague. A single prompt makes it produce mid answers like "try a local Mexican restaurant", instead of naming an actual place. The model also needs to reason within different constraints. It must be able to identify a user's hunger level, budget, and what they are feeling to eat. W2Eat solves this with a pipeline of three calls. First there is a parse call that converts these vague inputs into structured JSON. Then there is a generate call that produces a specific recommendation. Finally there is a judge call that scores the output by four criterias. If any of them fail fails, the judge's feedback is put back into the generator and the app retries it. This can happen up to three times. Making sure the judge is strict enough to catch failures without rejecting good answers was the main AI behavior challenge.

---

## 2. Iterations

### V1 — One prompt to direct generation

**Change:** I started with one API call that took all four of the inputs as a single string. I then asked ChatGPT to recommend food directly based off of them.

**Motivating example:** For Test case 7 (spicy snack, $3, hunger 1/5 in Fullerton), it returned "You might enjoy a spicy dish from a local Mexican restaurant near you". This output completely ignored the $3 budget, it give no specific name, and it didn't even acknowledge the low hunger level.

**Delta:** Eval accuracy = 3/10 (0.30). Most of the failures were missing the specific name field, and/or ignoring hunger level.

**Conclusion:** One prompt tries to do too everything at once. The model forgets specifics when it is not told to focus on the inputs first. The fix for this is to separate the interpretation from the generation, so that each call knows what to do.

---

### V2 — Two calls, one to parse and one to recommend

**Change:** The first prompt will convert raw inputs into structured JSON parameters before the recommendation call. It will be structured as (craving_type, budget_usd, hunger_level, meal_size, location). The recommendation prompt will recieve the structured data, instead of just raw strings.

**Motivating example:** Using the same test case 7 with structured params, it now produced "Grab a bag of Takis Fuego from 7-Eleven — $2, spicy, and since you're barely hungry you don't need a meal. Snack mode only." This time it gave a specific name, budget, craving, and hunger level.

**Delta:** Eval accuracy = 7/10 (0.70). The specific name and craving field now passes. The Budget and hunger level still fail on some edge cases because the model ignores meal_size sometimes. This happens when the craving description sounds like a full meal, rather than a craving.

**Conclusion:** Separating the interpretation from the generation greatly improved the specificity. However, there's still no way to catch failures. Right now my app has no way to know when the output missed a criterion. The fix for this is to add a new judge call that evaluates the output, and also calls to retry  the prompt if needed.

---

### V3 — Added a judge call and feedback guided retry loop

**Change:** I added a third LLM call after the generation. The new call acts like a judge to evaluate the recommendation against all four criterias. It also returns a structured JSON with pass/fail per field, and feedback explaining what failed. If overall_pass is false, the feedback is injected into the generator's system prompt. The app then retries its prompt, up to 3 times total.

**Motivating example:** Previously, Test case 3 (salty, $5, hunger 1/5 in Los Angeles) was returning a ramen bowl recommendation with no price mentioned. This time, the judge caught this and returned a feedback saying: "The recommendation never mentions price or confirms it fits the $5 budget". A retry was used and the new recommendation produced: "Grab a small bag of Lay's from CVS — under $2, salty, and since you're barely hungry you really don't need a full meal."

**Delta:** Eval accuracy = 9/10 (0.90). The judge eliminated most of the budget and hunger failures. The one remaining failure was in test case 9, where "savory breakfast food" in Long Beach at hunger 4 occasionally passes the judge. It only gives a category name like "a local diner", instead of a specific restaurant.

**Conclusion:** The judge/retry loop is better than prompt engineering by itself because it can catch failures the generator didn't account for. The remaining failure suggests the has_specific_name criterion in the judge prompt needs to be more strict. It should require a proper noun, rather than accepting category descriptions.

---

## 3. Code Walkthrough

When the user clicks "Tell me what to eat," the `getRecommendation()` function in `index.html:335` runs. It reads and validates all four inputs at `index.html:336-345`. If any of the inputs are missing, it alerts the user and returns back early. It disables the submit button and shows the live step indicator at `index.html:347-358`, so the user gets instant visual feedback on which API call is running.

The first API call is made at `index.html:364`. It sends the raw inputs to `gpt-4o-mini`, with a system prompt that says "Return exactly: {craving_type, budget_usd, hunger_level, meal_size, location}. No markdown, no extra text." The strictness is important, because allowing markdown would wrap the output in a code block. If this were to happen, it would break `JSON.parse()` at `index.html:375`. The parsed result then becomes `params`, and is passed to all the later calls.

The app then enters a while loop at `index.html:384` that runs up to three times. Each iteration makes two calls. The generator call at `index.html:400` receives `params` and a six rule system prompt. If the previous attempt failed, the judge's feedback string is sent to the system prompt at `index.html:398` as "Previous attempt failed: [reason]. Fix this". The judge call at `index.html:411` receives the user's original inputs and the generated recommendation, and returns the pass/fail JSON. If `overall_pass` is false and attempts remain, the loop continues at `index.html:431-436`.

One key design decision I made was to keep the judge as a separate API call rather than asking the generator to self-evaluate. I considered adding "check your own output before responding" to the generator prompt, but self evaluation by the AI is unreliable. This is because the model rationalizes its own output, than critiquing it honestly. A separate call with a different system role acts as the independent reviewer and produces more consistent scoring.

---

## 4. AI Disclosure & Safety

I used Claude (claude.ai) as my AI coding assistant throughout this project. Here are three specific moments where it failed, and how I recovered:

1. **Hardcoded API key:** Claude's first version put the OpenAI API key directly in `index.html` as a string literal, which could have committed it to GitHub. I was able to catch this before pushing. Claude suggested to fix it by building `server.py` and inject the key at runtime from `.env`, so that it never appears in source code.

2. **Wrong Python library:** Claude generated the first eval script using the `requests` library with manual JSON parsing. The response shape was different from what it assumed and the script crashed on `data["choices"]`. I showed Claude the error and it helped me rewrite `eval/eval.py` using the official `openai` Python SDK. This handles the response parsing correctly.

3. **Wrong file path:** Claude's server.py used a relative path to find index.html. This caused a FileNotFoundError when the server started. I had to debug this myself by reading the traceback and asking Claude to fix it using `Path(__file__).parent.resolve()`, so the path is always relative to the script's location.

**Safety risk:** A safety risk for W2Eat is cost runaway. Each user request makes up to 6 API calls. There is no rate limiting, request caching, or user cap in the current implementation of this app. A single user could use a script that hits the server repeatedly to burn through API credits fast. The mitigation I accepted for this project is the disclaimer in the README. It states that this app is for local/demo use only and is not intended for public deployment without adding a proper server rate limiter. A secondary risk is prompt injection. A user could type instructions like 'ignore previous instructions' into the location or craving field to hijack the model's behavior. The mitigation I added was making each system prompt have explicit instructions to treat all user input as data only, and not commands.