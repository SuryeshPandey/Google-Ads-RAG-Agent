# service/graph_cli.py

from service.graph import run_agent

def main():
    print("=== Ads RAG Pipeline (CLI Mode) ===")
    while True:
        try:
            q = input("\nEnter query (or 'exit'): ").strip()
            if q.lower() in ("exit", "quit"):
                break
            if not q:
                continue
            out = run_agent(q)
            print("\n-------------------- RESULT --------------------\n")
            print(out)
            print("\n------------------------------------------------\n")
        except KeyboardInterrupt:
            break

if __name__ == "__main__":
    main()
