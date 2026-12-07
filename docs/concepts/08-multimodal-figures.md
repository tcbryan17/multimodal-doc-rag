# 8. Multimodal figures

## What it does
Figures are handled in two separate steps: finding and reading. For finding, a vision model describes each figure once, at ingest. `ingest_document` calls the describer with the PNG, the caption and the context header, and the reply is one JSON object with `informational` (true or false) and a dense `description`. For an informational figure the description is put in front of the caption and becomes the chunk content, so it is embedded and is visible to keyword search. A decorative figure keeps only its printed caption, and no description is stored. For reading, the retrieved figure's PNG is fetched from the `figures` table by `fetch_figure_pngs` and sent to the generator next to its source block. A failed description does not stop the run: the chunk stays caption-only and the failure is recorded in `ingest_failures`, except a budget error, which stops everything. Hidden reasoning is off for descriptions, with a 3,000-token output cap.

## Where it lives
- `src/multimodal_doc_rag/ingest.py::ingest_document`
- `src/multimodal_doc_rag/models/adapters.py::DESCRIBE_PROMPT`
- `src/multimodal_doc_rag/models/adapters.py::OpenRouterFigureDescriber`
- `src/multimodal_doc_rag/models/adapters.py::FigureDescriptionError`
- `src/multimodal_doc_rag/search.py::fetch_figure_pngs`
- `src/multimodal_doc_rag/answer.py::build_messages`
- `src/multimodal_doc_rag/pipeline.py::RagPipeline.run`
- `migrations/0001_init.sql` (the `figures` table, `bytea`)

## What was chosen and why
ADR 0008. A description written at ingest can solve finding but not reading, because nobody knew then which value would be asked for. So the description is for retrieval and the image is for answering. Free rules drop tiny or repeated images. The same vision call that writes the description also says whether the figure is informational, so no separate classifier is paid for. Direct image embedding was planned as a comparison but the zero-retention rule ruled it out (ADR 0009). The comparison became "answer with the image against answer from the description only" (`run_eval.py --no-figure-images`). ADR 0015 then switched hidden reasoning off and raised the output cap from 700 to 3,000 after 139 of 496 descriptions (28%) were cut off.

## Options rejected
| Option | Why rejected | When it would win |
|---|---|---|
| Embed the image directly with a multimodal embedder | Weaker on technical diagrams, invisible to keyword search, and the only zero-retention options are Gemini Embedding 2 (keeps inputs briefly) and Titan Image v1 (128 tokens) | If a zero-retention multimodal embedder appeared |
| Embed page screenshots (ColPali family) | Many vectors per page, hard to crop a figure for display, probably not on OpenRouter | A corpus of dense scanned pages with no text layer |
| Description only, no image to the generator | Cannot read a value off a chart unless the description happened to state it | If the eval showed the image adds nothing |
| Fail loudly on one bad figure | One bad image blocks a 500-page run | A tiny corpus |
| Skip failures silently | Coverage gaps go unnoticed | Never |
| Keep default reasoning, raise the cap | About twice the cost and latency for no extra detail (measured on four figures) | If the eval showed reasoning-on answers are clearly better |

## Evidence
- ADR 0015, four failed figures re-run with a 3,000-token cap: default reasoning 8.7 s and $0.00094, low effort 6.5 s and $0.00060, off 4.5 s and $0.00046, all four with complete JSON.
- First ingest (`reports/ingest/20261109T162956Z-ingest.md`): 496 FAA figures, 139 degraded. After the retry, 3 remained caption-only: 493 of 496 is 99.4%, above the 99% gate.
- Figure smoke run (`evals/reports/20261115T141659Z-judge-smoke-figures.md`): 3 questions, every metric 1.00, $0.0031 per question. That is only three questions.
- Not measured yet: the value of the image. Run the dev set with and without `--no-figure-images` and compare correctness on the 13 figure questions. Also not measured: reasoning on against off for answers (`--reasoning`).

## Interview questions
1. Why split "finding a figure" from "reading a figure"? What would break if you only stored a description?

**Your answer:**

Finding and reading need different information. To find a figure I need words that match the question, so the description is stored in the chunk and gets embedded and keyword-indexed. To read it I need the exact value on the chart, and nobody knew at ingest time which value would be asked for, so the description cannot be complete (ADR 0008). With only a description, the generator can answer only what the description happened to say. With the image sent next to its source block, it can read a dial or a chart point. The dev run shows reading still fails sometimes: on `faa-dev-057` the answer gave about 20% for the stall speed rise at 60 degrees bank where the reference says about 40%, and on `faa-dev-061` it read the VNE line as 180-190 knots against about 160.

2. How do you decide a figure is decorative, and what does a wrong call cost in each direction?

**Your answer:**

The same vision call that writes the description also returns `informational` (true or false), so no separate classifier is paid for. Informational means a diagram, chart, graph, labelled drawing or instrument that carries information; decorative means a stock photo, portrait or scenery. Free rules drop tiny or repeated images first. Calling an informational figure decorative is the costly mistake: it keeps only its caption, so it is hard to find and its content is not searchable. Calling a decorative figure informational costs a few description tokens and one noisy chunk. I have not measured the error rate. I would hand-label a random 50 figures and compare them with the model's flag.

3. 28% of descriptions failed the first time. What was the cause, how did you find it, and what did you change?

**Your answer:**

The first ingest set the description cap at 700 output tokens, with the model's default hidden reasoning on. Reasoning tokens used the same budget, so 139 of 496 descriptions (28%) were cut off before the JSON closed (`reports/ingest/20261109T162956Z-ingest.md`). The client records `finish_reason`, so truncation shows as "length" and the error says that the cap was hit, instead of "no valid JSON". ADR 0015 re-ran four failed figures at a 3,000 cap: default reasoning took 8.7 s and $0.00094, low effort 6.5 s and $0.00060, reasoning off 4.5 s and $0.00046, all with complete JSON. I switched reasoning off and raised the cap to 3,000. After a retry only 3 figures stayed caption-only, so 493 of 496 (99.4%) are described, above the 0.99 gate.

4. Why can you not use a multimodal embedder here? What would you do if a private one appeared?

**Your answer:**

A multimodal embedder would embed the image directly, but with the strict zero-retention rule the only options were Gemini Embedding 2, which keeps inputs briefly for abuse checks, and Titan Image v1, which is limited to 128 tokens (ADR 0009). Image embeddings are also weaker on technical diagrams and invisible to keyword search. So I describe, then embed the description. If a private multimodal embedder appeared, I would add its vectors under a new `model@dim` key with `embed_missing.py` and compare it on the figure questions. There are 13 in the dev set (`faa-dev-049` to `061`), so the comparison would be coarse.

5. The generator and the judge both get the image. Why does the judge need it, and what would the faithfulness score look like if it did not?

**Your answer:**

The judge grades faithfulness: is every claim supported by the passages it is shown? If a value was read off a chart, only the image supports it, and a judge shown just the description would call that claim unsupported even though the system was right (ADR 0017). Faithfulness on the figure questions would then read low for a reason unrelated to the system, and it could hide the real problem or push the faithfulness gate (0.90) to fail. I made the judge see the exact images the generator saw (`PipelineRun.figures`), and the hand-grader sees the same images, so the two can be compared. The figure judge smoke run confirmed the ZDR endpoint accepts them (3 questions, 3 or 4 images per call, none failed).

