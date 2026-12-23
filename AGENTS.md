# AGENTS.md — operating instructions

**Read `GAME_SPEC.md` in full before editing anything.** It is the single source of truth.

## Run
```bash
pip install fastapi uvicorn reportlab
python run.py                 # main UI :7860  ·  agent UI :7860/agent
python bookgen.py --easy 3 --medium 5 --hard 2   # offline CLI book