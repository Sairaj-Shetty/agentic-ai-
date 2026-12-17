# Research report

**Mode:** corpus. Evidence checks establish quote presence, not factual truth.

## Executive summary
Collected 2 unique source(s); 6 quote-supported finding(s).

## Research objectives
Compare SSRF and prompt injection defenses in research assistants

- Locate relevant bundled OWASP guidance
- Extract evidence and check quotation support
- Report scope limitations and remaining gaps

## Key findings
- **LLM Prompt Injection Prevention Cheat Sheet:** For an original case study, see \[the GitLab Duo prompt injection research\]\(https://www\.legitsecurity\.com/blog/remote\-prompt\-injection\-in\-gitlab\-duo\)\. [Safd1ce5ba999] 
- **LLM Prompt Injection Prevention Cheat Sheet:** \- See \[Visual Prompt Injection research\]\(https://arxiv\.org/abs/2506\.02456\) for examples [Safd1ce5ba999] 
- **LLM Prompt Injection Prevention Cheat Sheet:** These examples illustrate formatting only\. They do not establish prompt\-injection resistance or authorize actions; enforce permissions at the \[tool boundary\]\(\#agent\-specific\-defenses\)\. [Safd1ce5ba999] 
- **Server Side Request Forgery Prevention Cheat Sheet:** \- If the application is vulnerable to \[XML eXternal Entity \(XXE\) injection\]\(https://portswigger\.net/web\-security/xxe\) then it can be exploited to perform a \[SSRF attack\]\(https://portswigger\.net/web\-security/xxe\#exploiting\-xxe\-to\-perform\-ssrf\-attacks\), take a look at the \[XXE cheat sheet\]\(XML\_External\_Entity\_Prevention\_Cheat\_Sheet\.md\) to learn how to prevent the exposure to XXE\. [S30fc71cbfd8c] 
- **Server Side Request Forgery Prevention Cheat Sheet:** The objective of the cheat sheet is to provide advice regarding the protection against \[Server Side Request Forgery\]\(https://www\.acunetix\.com/blog/articles/server\-side\-request\-forgery\-vulnerability/\) \(SSRF\) attack\. [S30fc71cbfd8c] 
- **Server Side Request Forgery Prevention Cheat Sheet:** This cheat sheet will focus on the defensive point of view and will not explain how to perform this attack\. This \[talk\]\(\.\./assets/Server\_Side\_Request\_Forgery\_Prevention\_Cheat\_Sheet\_Orange\_Tsai\_Talk\.pdf\) from the security researcher \[Orange Tsai\]\(https://twitter\.com/orange\_8361\) as well as this \[document\]\(\.\./assets/Server\_Side\_Request\_Forgery\_Prevention\_Cheat\_Sheet\_SSRF\_Bible\.pdf\) provide techniques on how to perform this kind of attack\. [S30fc71cbfd8c] 

## Comparative analysis
| Source | Quote-supported findings | Date |
|---|---:|---|
| LLM Prompt Injection Prevention Cheat Sheet [Safd1ce5ba999] | 3 | Unknown |
| Server Side Request Forgery Prevention Cheat Sheet [S30fc71cbfd8c] | 3 | Unknown |

### Analyst observations (not independently verified)
- Offline extractive baseline: no LLM synthesis or independent corroboration\.

## Evidence and citations
Every finding above includes an exact quote matched against the stored extracted document. Multiple sources can share a publisher; duplication checks do not prove independence.

## Limitations and unanswered questions
- Quote matching checks citation integrity, not entailment, truth, completeness or publisher reliability\.
- Publication dates may be missing\. No automatic freshness guarantee\.
- Retrieved material is untrusted; no document can grant tool permissions\.
- Corpus mode covers only two revision\-pinned OWASP security guides; it cannot research arbitrary topics or current events\.

## Conclusion
Use the quoted evidence within the documented source scope. Unanswered questions require additional research; absence of evidence is not evidence of absence.

## Reference list
- [Safd1ce5ba999] LLM Prompt Injection Prevention Cheat Sheet — <https://github.com/OWASP/CheatSheetSeries/blob/6cd86047a32bb846a14979906475462cecd7cb7e/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.md>. Published: unknown; retrieved: 2026-12-17T18:13:14.221542Z.
  - Publisher identity and factual accuracy are not automatically established\.
  - Publication date unavailable; freshness cannot be established\.
  - Potential instruction\-like content detected; treated as untrusted data\.
- [S30fc71cbfd8c] Server Side Request Forgery Prevention Cheat Sheet — <https://github.com/OWASP/CheatSheetSeries/blob/6cd86047a32bb846a14979906475462cecd7cb7e/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.md>. Published: unknown; retrieved: 2026-12-17T18:13:14.223688Z.
  - Publisher identity and factual accuracy are not automatically established\.
  - Publication date unavailable; freshness cannot be established\.