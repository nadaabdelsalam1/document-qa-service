# Evaluation report

## Setup
13 questions over three indexed documents: two small sample PDFs and the paper "Attention Is All You Need"
(arXiv:1706.03762). Nine questions are answerable. Four are unanswerable: one clearly off-topic (quantum
entanglement) and three near-misses about topics related to the paper but not covered in it (BERT's
pretraining objective, GPT-3's parameter count, English-to-Chinese BLEU).

Each configuration starts from an empty database, ingests the PDFs, and runs every question through
`/v1/search` and `/v1/chat`. `bash eval/run_all.sh` runs three chunk sizes (overlap = 10% of the size).
Raw per-question results are in `eval/results/`.

Metrics:
- `hit_at_k`: the expected document appears among the top 5 search hits.
- `top1`: the expected document is the first hit.
- `keyword_hit`: the retrieved text contains at least one expected keyword.
- `cited_correct_doc`: the chat answer cites the expected document.
- `refused when unanswerable`: share of unanswerable questions the service declined to answer.

## Results

| Chunk size (chars) | Total chunks | hit_at_k | top1 | keyword_hit | cited_correct_doc | Refused when unanswerable |
|---|---|---|---|---|---|---|
| 250 | 255 | 1.0 | 1.0 | 0.78 | 1.0 | 0.0 |
| 500 | 124 | 1.0 | 1.0 | 0.89 | 1.0 | 0.0 |
| 1000 | 64 | 1.0 | 1.0 | 0.89 | 1.0 | 0.25 |

## Findings
- **Retrieval finds the right document at every chunk size.** `hit_at_k`, `top1` and `cited_correct_doc` are 1.0
  everywhere. With three documents this is the easy part, so these metrics don't separate the configurations.
- **Small chunks were the weakest on keyword hits.** At 250 characters 7 of 9 answerable questions retrieved
  an expected keyword, against 8 of 9 at 500 and 1000. I didn't investigate which questions missed. Answers
  that span several sentences are the likely cause, because small chunks split them.
- **Chunk size changed confidence on the small sample document.** For the block-quote question, confidence was
  1.0 at 250 and 500 characters but 0.76 at 1000, which is consistent with larger chunks diluting the match.
  This is one question, so it's a hint and not a conclusion.
- **The relevance threshold can't separate near-misses from real answers.** The service answered all three
  near-miss questions at every chunk size, with confidence between 0.67 and 1.0. Correct answers had
  confidence between 0.76 and 1.0, so the two ranges overlap and no cutoff would separate them.
- **The threshold is also fragile for unrelated questions.** The off-topic question was answered at 250 and 500
  characters (low confidence, 0.21 and 0.26, so just above the 0.55 cutoff) and refused at 1000. The only
  refusal in the whole evaluation was this one.
- **Confidence is a weak signal.** It reaches 1.0 for most answerable questions, and several wrong answers
  scored above 0.8.

## Limitations
- Small question set (13), one real document, and no repeated runs.
- The mock model quotes the best passage, so whether a question is answered depends only on the retrieval
  score cutoff.
- The threshold (0.55) was set by hand and not tuned against the data.

## Next steps
- Use a real model prompted to answer only from the passages and to say when the answer isn't there. That can
  handle near-misses, which a score cutoff can't.
- Sweep the threshold on a larger question set to quantify the trade-off between answering real questions
  and refusing near-misses.
- Add more real documents and more multi-sentence questions to separate chunk sizes properly.