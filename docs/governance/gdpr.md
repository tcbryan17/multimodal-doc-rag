# UK GDPR and EU GDPR

Not legal advice.

Status: reviewed by Claude for the owner, 2026-12-02 (see [review-2026-12-02.md](review-2026-12-02.md)). Drafted 2026-11-26.

This note records how the demo handles personal data. It is written for the owner, who is UK-based. The UK GDPR and the Data Protection Act 2018 apply to the owner's processing. The EU GDPR may also apply to visitors in the EU (Art. 3(2): offering a service to people in the EU). The UK GDPR was amended by the Data (Use and Access) Act 2025. On 2026-12-02 the articles used below were checked against the current UK text on legislation.gov.uk (Arts. 6, 11, 30, 33) and the EU text (Arts. 3, 13, 14, 27, 34, 35). The one amendment that touches this note is the new Art. 6(1)(ea) "recognised legitimate interest", which does not apply here (see section 3), and the new statutory complaints handling duty (see section 5).

Nothing is deployed yet. Every "planned" item below is a plan, not a fact about a running system. The UK and EU texts share the same numbering for the articles used here. Open items from the first draft are resolved below as review decisions, with the reason for each, in [review-2026-12-02.md](review-2026-12-02.md). Decisions that need an account, a signature or a payment are still the owner's to carry out, and are listed in section 9.

## 1. Scope and roles

- **Controller.** The owner decides why and how personal data is processed for the demo, so the owner is the controller. Scope here is the live demo and the local build. **Decision (2026-12-02):** the controller is the owner as an individual, because this is a personal portfolio demo with no company behind it. If the owner incorporates, or runs the demo for an employer, this note is redone.
- **Processors (planned, none contracted yet):**
  - OpenRouter, which routes every model call ([ADR 0002](../decisions/0002-openrouter-for-all-model-calls.md)).
  - The model providers behind OpenRouter's zero-data-retention endpoints (for example the embedding, reranking and generation providers named in [ADR 0009](../decisions/0009-models-and-privacy.md)).
  - Fly.io, which runs the API container ([ADR 0021](../decisions/0021-deployment-hosting-logging-and-review-owners.md)).
  - Neon, which hosts Postgres. It holds public documents only, not visitor data.
- **Decision (2026-12-02):** the working position is that OpenRouter and Fly.io act as processors for the owner. The model providers act as OpenRouter's sub-processors for the single request they serve. Neon is a processor but holds no visitor data. Reason: each only handles data on the owner's instructions to deliver the service. This could not be confirmed from the providers' own terms. OpenRouter's privacy policy never says "controller" or "processor", and the Fly and Neon agreements were not readable from here. So the position stands until the owner reads and accepts each provider's data processing terms (section 9).
- **Other repo.** The `agent-orchestration` repo plans to use Companies House accounts that name directors (its `CLAUDE.md` describes a human-verified dataset from scanned accounts). It needs its own record of processing. Do not reuse this one.

## 2. Record of processing (Art. 30 style)

A small controller may be exempt from a full Art. 30 record, but processing that is not occasional removes the exemption. A short record is cheap and useful. This one is in the style of Art. 30.

| Activity | Personal data | Data subjects | Purpose | Lawful basis (Art. 6) | Retention | Recipients | Transfers |
|---|---|---|---|---|---|---|---|
| 1. 10-K corpus in the index | Names and public roles of directors and officers, signatures, compensation references, biographies ([data card, section 3](data-card.md)) | Executives and directors of Apple, Microsoft, J&J, Costco | Answer questions about public filings | Legitimate interest, Art. 6(1)(f). See the balancing test below | Until the index is deleted. Local DB kept until `docker compose down -v` ([data card, section 5](data-card.md)) | Neon (storage), model providers (chunk text at ingest, ZDR) | US providers, see section 4 |
| 2. Live question text | Whatever a visitor types. Not expected to be personal, but visitors could type some | Visitors | Embed, rerank and answer the question | Legitimate interest, Art. 6(1)(f), with the test in section 3 (no consent mechanism is planned, and a consent banner on a demo is out of proportion) | Not stored by us. Not logged ([ADR 0021](../decisions/0021-deployment-hosting-logging-and-review-owners.md), `test_question_text_is_never_logged`). Providers: zero data retention requested on every call ([ADR 0009](../decisions/0009-models-and-privacy.md), control C16) | OpenRouter and the model providers | US providers, see section 4 |
| 3. Visitor IP addresses | IP address (online identifier) | Visitors | Per-IP rate limiting, abuse control | Legitimate interest, Art. 6(1)(f). See the balancing test below | In memory only, in a sliding window of up to one day ([`ratelimit.py`](../../src/multimodal_doc_rag/ratelimit.py): `DAY_S`, at most 10,000 addresses tracked). Lost on restart. Platform request logs: **unknown, to check** (Fly). The container starts uvicorn with `--no-access-log` ([ADR 0031](../decisions/0031-ai-marking-header-and-no-access-log.md), control C45), so the process prints no peer addresses. Behind Fly's proxy the peer is expected to be the proxy, not the visitor, but this is not proven, and it matters only for the platform's own logs now | The process only. Fly sees the IP as the hosting platform | Fly's region, chosen in section 4 |

Not covered by the record because they do not happen:

- There is no user account, no cookie set by the API, and no stored question history.
- `/stats` holds counters only, never question text or IPs ([`stats.py`](../../src/multimodal_doc_rag/stats.py)).
- The one application log line on `/ask` carries latency, citation count and an idk flag ([`api.py`](../../src/multimodal_doc_rag/api.py)), and `test_question_text_is_never_logged` proves the question is absent from it. The review also checked that `/stats` returns counters only (`stats.py`, behind a bearer token, 404 when no token is set) and that nothing in `ratelimit.py` writes to disk.
- The container starts uvicorn with `--no-access-log` (done in [ADR 0031](../decisions/0031-ai-marking-header-and-no-access-log.md), control C45; `tests/test_api_hardening.py::test_dockerfile_starts_uvicorn_without_the_access_log`). The app prints no peer addresses. A search of `src/` found one log call, the `/ask` line with latency, citation count and idk flag. The IP is used only as an in-memory rate-limit key.

## 3. Legitimate interest balancing (short)

Three-part test: purpose, necessity, balance.

**Activity 1, public-role data in 10-Ks.**
- *Purpose:* a portfolio demo of document Q&A over public filings.
- *Necessity:* the filings name these people. Removing them would break the documents. The system does not profile, aggregate or extract data about individuals.
- *Balance:* the data is published by law for investors, and the filers are public-company officers. The effect on them is minimal. The system adds nothing new about them. Reasonable expectation: high. **Outcome:** passes. Revisit if someone objects, or if the system starts answering questions that profile named people.

*Notice to those named.* Art. 14 would require telling every director and officer that their data is processed, because it did not come from them. Art. 14(5)(b) exempts this where it would involve a disproportionate effort, provided the controller makes the information public. Review decision: rely on Art. 14(5)(b), and make the information public through the privacy notice (section 8), which names the 10-K corpus and the way to object. Reason: there are hundreds of named people in the filings, the filings are already public, and the system adds nothing about them.
*Sensitive and offence data.* Some 10-K legal-proceedings text can mention criminal or regulatory matters. There is no filter and none is planned. Reason: the text is part of a public filing, the processing is not large-scale profiling, and an objection or erasure request is handled by deleting the chunks (section 5).

**Activity 2, live question text sent to model providers.** (Added in review, 2026-12-02.)
- *Purpose:* answer the visitor's own question, which is the point of the service they chose to use.
- *Necessity:* the text has to reach an embedding model, a reranker and a generator to be answered at all. Nothing is kept for any other purpose, and the question is not logged or stored by us.
- *Balance:* visitors expect a typed question to be processed to get an answer. Every request demands zero data retention and no data collection from the providers (control C16, [ADR 0009](../decisions/0009-models-and-privacy.md)), and the privacy notice will warn visitors not to type personal data. The residual risk is a visitor who types personal data anyway, and the effect on them is small because nothing is stored. **Outcome:** passes. Consent was considered and rejected, because it would add a banner and a consent record for data we do not keep. The UK "recognised legitimate interest" basis in Art. 6(1)(ea) does not apply, because it is limited to the purposes listed in the Act's Annex 1.

**Activity 3, IP addresses in the rate limiter.**
- *Purpose:* stop scripted abuse and cap spend ([control matrix C26](control-matrix.md)).
- *Necessity:* a per-visitor limit needs some identifier. The IP is the least intrusive one available. It is held in memory only and not written to disk by our code.
- *Balance:* visitors would expect basic abuse protection on a public API. The impact is low and short-lived. **Outcome:** passes for the in-memory counts. Retention decision: IPs stay in memory only, for at most the one-day window, and are never written to disk by our code. Reason: a restart losing the counts is an accepted weakness already (see `ratelimit.py`), and it keeps retention at its minimum. The platform's own logs are the open question; uvicorn's access log is now off (section 2, ADR 0031), which was the part under our control.

## 4. International transfers

Model providers and platforms are likely US-based or use US sub-processors. Transfers from the UK or EU need a valid mechanism. The usual routes are:

- the **UK International Data Transfer Agreement (IDTA)** or the **UK Addendum to the EU SCCs**, for UK exporters;
- the **EU Standard Contractual Clauses (SCCs)**, for EU exporters;
- the **EU-US Data Privacy Framework**, and the **UK Extension to it** (the UK-US data bridge), if the provider is certified.

| Provider | Mechanism | Status |
|---|---|---|
| OpenRouter | Its privacy policy (read 2026-12-02) says transfers outside the EEA and UK rely on adequacy decisions and standard contractual clauses (SCCs). It does not mention a UK addendum or the Data Privacy Framework | Partly checked. The owner should confirm that the UK addendum to the SCCs, or the UK-US data bridge, is covered when accepting the data processing terms |
| Model providers behind the ZDR endpoints | Whatever each provider has with OpenRouter. Not visible to us | Not verifiable. Mitigated by zero data retention on every request (C16) |
| Fly.io | Not readable from here (its data processing page failed to load) | To verify at account setup |
| Neon | Its agreement now sits under its parent company's terms, and the page read did not state a mechanism. Holds public documents only, so low risk | To verify at account setup |

**Region decision (2026-12-02):** deploy both in London if offered at account setup (Fly `lhr`, Neon AWS `eu-west-2`), otherwise the nearest EU region (Frankfurt). Reason: the visitors and the owner are mainly in the UK and Europe, and UK-to-EEA transfers need no extra mechanism under the UK's adequacy rules, so the only transfers left are the model calls. `fly.toml` sets no region today. Adding `primary_region` is a deploy-time step, not made in this review. Zero data retention ([ADR 0009](../decisions/0009-models-and-privacy.md)) lowers the risk of transferred question text, but does not remove the need for a mechanism.

## 5. Data subject rights

Rights: access, rectification, erasure, restriction, portability and objection (Arts. 15 to 21, confirmed 2026-12-02 against the Art. 11 text that refers to Arts. 15 to 20).

- **What exists to find:** nothing identifies a visitor in storage. Questions are not logged. IP counts are in memory and keyed by IP, with no link to any person.
- **How a request would be handled:**
  1. Acknowledge within the legal deadline (one month from receipt, Art. 12(3), extendable in some cases). Art. 12 was not re-fetched in this review, so the one-month figure rests on the well-known text and is the one thing here worth a glance before launch.
  2. For a visitor request: reply that question text is not stored, IP counts are in memory and expire within a day, and the owner cannot link either to a person. Art. 11 allows this answer where the controller cannot identify the person. Offer to check the platform's logs if the person gives the IP and a time window.
  3. For an executive or director named in a 10-K: the data is a public filing. For an objection (Art. 21) or erasure request, the owner can delete the relevant chunks from the index and record the decision. Assess each request on its facts.
- **Complaints.** Since the Data (Use and Access) Act 2025 complaints rules came into force (the ICO's June 2026 notice), a controller has to offer an understandable way to complain, acknowledge a complaint within 30 days, look into it and say what the outcome was. The ICO page mentioned no exemption for small controllers. Review decision: the privacy notice gives the same contact for complaints as for requests, and the 30-day acknowledgement is the owner's target.
- **Where requests go:** the contact route on the portfolio site, which the privacy notice must name. Review decision: reuse the existing site contact and do not open a new mailbox. The address itself is the owner's to supply (section 9).

## 6. DPIA screening

A DPIA (Art. 35(1)) is needed where processing, especially with new technologies, is likely to cause high risk. Art. 35(3) names three always-in cases: systematic and extensive profiling with significant effects, large-scale special-category or offence data, and large-scale systematic monitoring of public areas. The ICO and EU regulators also publish longer criteria lists, which were not re-read here. Screening against the common criteria:

| Criterion | This demo |
|---|---|
| Large-scale processing of special-category or criminal-offence data | No. Not expected in the corpus or questions |
| Systematic monitoring of people | No |
| Profiling or automated decisions with legal or similar effect | No. The system answers questions and takes no action |
| Vulnerable data subjects | No |
| Large scale | No. A demo with per-IP limits and a daily spend cap ([C26](control-matrix.md)) |
| Innovative technology | Yes, a generative model is used. Mitigated by zero data retention and no logging |
| Matching or combining datasets | No |

**Conclusion:** a full DPIA is likely not required. Record this screening. **Revisit if** question text starts to be logged, accounts or uploads are added, or user data is sent to a new provider.

## 7. Security of processing (Art. 32)

Existing controls, by link to the [control matrix](control-matrix.md). All deployment controls are planned until a deployment exists.

- Zero data retention and data-collection deny on every model request: C16 (implemented).
- Question text never logged: C20 (planned until deployed).
- Key kept as a `SecretStr`, never logged: C17 (implemented).
- Body size limit, security headers, bounded concurrency: C38 to C40 (planned until deployed).
- Read-only database role and non-root container: C31 (planned until deployed).
- Rate limits and spend cap: C26 (planned until deployed).
- Repository controls and secret scanning: C41, C42 (implemented).
- Incident handling and the 72-hour rule: [incident-response.md](incident-response.md).

## 8. Privacy notice (Art. 13)

**Required before deployment**, shipped with the AI notice (C15) on the portfolio site's ask page. It must say in plain words:

- who the controller is and how to contact them;
- what is processed: the question text (sent to model providers, not stored by us) and IP addresses (in memory for rate limiting, up to a day, plus platform logs);
- the purposes, the lawful basis (legitimate interests) and what those interests are (Art. 13(1)(d));
- the recipients: OpenRouter, the model providers, Fly.io;
- international transfers and the mechanism used;
- retention, as in section 2;
- the rights, how to complain to the owner, and the right to complain to the ICO (and the visitor's own authority if in the EU);
- that the 10-K corpus names directors and officers as published in public filings, and how one of them can object (the Art. 14(5)(b) point in section 3);
- a warning not to type personal data into questions.

The README disclaimer ("Not financial, legal, or flight-training advice") is not a privacy notice.

## 9. Open items and review decisions

Decisions taken in the 2026-12-02 review are marked "Decided". The reasons are in the sections above and in [review-2026-12-02.md](review-2026-12-02.md). The owner can overrule any of them. Items still open need the owner's account, signature, payment or address, and are not ticked.

- [x] Region for Fly and Neon. **Decided:** London if offered, otherwise the nearest EU region (section 4). Setting it in `fly.toml` happens at deploy.
- [ ] Get and file data processing terms (DPAs) for OpenRouter, Fly.io and Neon, and confirm the UK addendum or the UK-US data bridge for OpenRouter. Needs the owner's accounts.
- [ ] Find out how long Fly keeps request logs, and whether they hold IPs. Same for Neon logs. Not known from the repo and not readable from here. **Done** in the meantime: uvicorn's access log is off (`--no-access-log`, ADR 0031), so only the platform's logs remain in question.
- [ ] Write and publish the privacy notice (section 8), with C15. Contents are fixed above. The wording and the contact address are the owner's.
- [ ] Confirm the transfer mechanism for each provider (section 4). The owner's step at account setup.
- [ ] Check whether an ICO data protection fee applies. The ICO says organisations, including sole traders, that use personal information must pay unless exempt, and its self-assessment decides. The exemptions could not be read here. **Decided:** assume it applies until the self-assessment says otherwise. The owner runs the self-assessment before launch.
- [x] EU representative under Art. 27. **Decided:** none. Art. 27 only bites if the EU GDPR applies through Art. 3(2), meaning the demo offers a service to people in the EU. It is an English-language personal portfolio that does not target the EU, so Art. 3(2) probably does not apply. If it did, Art. 27(2)(a) exempts occasional, low-risk processing without large-scale sensitive data. Revisit if the site starts marketing to EU recruiters or companies.
- [x] Balancing tests in section 3. **Decided:** accepted for activities 1, 2 and 3, subject to the platform-log caveat on activity 3.
- [x] Lawful basis for visitor questions. **Decided:** legitimate interests, Art. 6(1)(f), with the test in section 3.
- [x] Directors named in 10-Ks. **Decided:** legitimate interests, public filings, notice by Art. 14(5)(b) through the privacy notice (section 3).
- [x] Retention of rate-limiter IPs. **Decided:** in memory only, at most one day, never written to disk by our code.
- [ ] Start a separate record for `agent-orchestration` before it ingests Companies House data. That is another repository, so it was not done here.
