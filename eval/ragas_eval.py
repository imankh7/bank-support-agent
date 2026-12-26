import json
import os
import sys
import warnings
from pathlib import Path

os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")
warnings.filterwarnings("ignore", category=DeprecationWarning)

from langchain_aws import BedrockEmbeddings, ChatBedrockConverse  # noqa: E402
from ragas import EvaluationDataset, RunConfig, evaluate  # noqa: E402
from ragas.embeddings import LangchainEmbeddingsWrapper  # noqa: E402
from ragas.llms import LangchainLLMWrapper  # noqa: E402
from ragas.metrics import (  # noqa: E402
    Faithfulness,
    LLMContextPrecisionWithReference,
    LLMContextRecall,
    ResponseRelevancy,
)

REGION = "us-east-2"
JUDGE = "us.amazon.nova-pro-v1:0"
GOLD = Path("eval/gold.jsonl")
RESULTS = Path(os.environ.get("EVAL_RESULTS", "eval/results"))
COLUMNS = {
    "faithfulness": "faithful",
    "answer_relevancy": "relevant",
    "llm_context_precision_with_reference": "precision",
    "context_recall": "recall",
}


def finished(result) -> bool:
    # Bedrock says "end_turn" where Ragas expects "stop".
    return all(
        g.message.response_metadata.get("stopReason") == "end_turn"
        for generations in result.generations
        for g in generations
    )


def load_rows(path: Path) -> tuple[list[dict], list[dict]]:
    gold = {}
    for line in GOLD.read_text().splitlines():
        if line.strip():
            case = json.loads(line)
            gold[case["id"]] = case
    results = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    # Only retrieve-route answers: on other routes the reply reports tool results
    # ("ticket #3 was opened") that aren't in the passages, so faithfulness would
    # count true statements as made up.
    kept = [
        r
        for r in results
        if "reference" in gold.get(r["id"], {}) and r["contexts"] and r["route"] == "retrieve"
    ]
    rows = [
        {
            "user_input": r["question"],
            "response": r["reply"],
            "retrieved_contexts": r["contexts"],
            "reference": gold[r["id"]]["reference"],
        }
        for r in kept
    ]
    return kept, rows


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else sorted(RESULTS.glob("*.jsonl"))[-1]
    kept, rows = load_rows(path)
    print(f"Scoring {len(rows)} answers from {path} with {JUDGE}")

    llm = LangchainLLMWrapper(
        ChatBedrockConverse(model=JUDGE, region_name=REGION, temperature=0, max_tokens=2048),
        is_finished_parser=finished,
    )
    embeddings = LangchainEmbeddingsWrapper(
        BedrockEmbeddings(model_id="amazon.titan-embed-text-v2:0", region_name=REGION)
    )
    scores = evaluate(
        EvaluationDataset.from_list(rows),
        metrics=[Faithfulness(), ResponseRelevancy(), LLMContextPrecisionWithReference(), LLMContextRecall()],
        llm=llm,
        embeddings=embeddings,
        run_config=RunConfig(max_workers=3, max_retries=10),
        show_progress=False,
    ).to_pandas()

    print(f"\n{'id':>3} {'faithful':>8} {'relevant':>8} {'precision':>9} {'recall':>6} {'grounding':>9}  question")
    for r, (_, s) in zip(kept, scores.iterrows()):
        grounding = (r["grounding"] or {}).get("GROUNDING")
        values = [f"{s[c]:>{len(n) if len(n) > 6 else 6}.2f}" for c, n in COLUMNS.items()]
        g = f"{grounding:9.2f}" if grounding is not None else f"{'-':>9}"
        print(f"{r['id']:>3} {values[0]:>8} {values[1]:>8} {values[2]:>9} {values[3]:>6} {g}  {r['question'][:45]}")
    averages = "  ".join(f"{n} {scores[c].mean():.2f}" for c, n in COLUMNS.items())
    print(f"\nAverage: {averages}")

    out = path.with_name(path.stem + "-ragas.jsonl")
    with out.open("w") as file:
        for r, (_, s) in zip(kept, scores.iterrows()):
            file.write(json.dumps({"id": r["id"], **{n: s[c] for c, n in COLUMNS.items()}}) + "\n")
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
