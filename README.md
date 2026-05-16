# cpsc254-final
Tell it your location, craving, budget, and hunger level — it tells you exactly what to eat.
 
## Setup
 
**Requirements:** Python 3.11+
 
1. Clone the repo and enter the directory:
   ```
   git clone https://github.com/jruiz21/cpsc254-final.git
   cd cpsc254-final
   ```
 
2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
   or
   ```
   pip3 install -r requirements.txt
   ```
 
3. Create your `.env` file:
   ```
   cp .env.example .env
   ```
   Then open `.env` and paste your OpenAI API key:
   ```
   OPENAI_API_KEY=sk-...
   ```
 
## Run the app
 
```
python server.py
```
or
```
python3 server.py
```
 
Then open your browser and go to: **http://localhost:8000**
 
## Run the eval
 
```
python eval/eval.py
```
or
```
python3 eval/eval.py
```
 
Results will be printed to the terminal and saved to `eval/results.json`.
 
## How it works
 
W2Eat uses three sequential LLM calls:
 
1. Parse call — interprets vague inputs into structured JSON
2. Generate call — produces a specific food recommendation
3. Judge call — scores the output on 4 criteria and triggers a retry if any fail (up to 3 attempts)
 
## Project structure
 
```
W2Eat/
├── index.html        # Frontend UI
├── server.py         # Local dev server (injects API key)
├── requirements.txt  # Pinned Python dependencies
├── .env.example      # Environment variable template
├── eval/
│   ├── eval.py       # Evaluation script
│   └── results.json  # Generated eval results (after running eval)
└── README.md
```
