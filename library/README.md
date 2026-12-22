# The guide list

[guides.json](guides.json) lists 48 free engineering and security guides. [guides.lock.json](guides.lock.json) pins the exact version of each. The guide text itself stays on your computer in `.cache/`, because several guides may not be republished.

"Best" is an editor's pick, not a measured ranking. A guide got in by being written by the people who own the standard or run the systems, being specific enough to act on, and having terms that allow a private copy.

## Timeless or 2026-specific

Every guide has an `age` in [guides.json](guides.json), and search prints it. We checked when each one last changed on 2026-12-22.

- **Timeless (11):** the ideas will still hold in ten years, such as code review, Git, on-call and testing.
- **Ageing (5):** still useful, but check names and versions. These are The Architecture of Open Source Applications, the System Design Primer, The Art of Command Line, JavaScript Testing Best Practices and 12-Factor Agents.
- **Current (32):** standards, security lists, web and AI guidance. Their owners change them, so the pinned copy can fall behind. `python3 scripts/upkeep.py guides` says which have.

Which group a guide belongs in is our call. [INFERRED]

## A reading path

Read these in order, about one a week, and build something small after each. The order is a suggestion. [INFERRED]

1. [The Missing Semester](https://missing.csail.mit.edu/): shell, Git and debugging, so nothing after this feels slow.
2. [Pro Git](https://git-scm.com/book/en/v2), chapters 2, 3 and 7.
3. [Google's code review guide](https://google.github.io/eng-practices/review/): short, and it teaches what good code looks like.
4. [Learn Go with Tests](https://quii.gitbook.io/learn-go-with-tests/): the first few chapters teach test-first work, even if you never use Go again.
5. [OWASP Top 10](https://owasp.org/Top10/), then do Lab 9 (Juice Shop) in the Cyber Learning Atlas.
6. [OWASP Cheat Sheets](https://cheatsheetseries.owasp.org/): read Password Storage, Session Management and Authorization, then check one of your own apps against them.
7. [How To Secure A Linux Server](https://github.com/imthenachoman/How-To-Secure-A-Linux-Server) with Lab 3.
8. [The System Design Primer](https://github.com/donnemartin/system-design-primer): work the URL shortener before reading its answer.
9. [Software Engineering at Google](https://abseil.io/resources/swe-book), chapters 1, 9 and 11 to 14.
10. [Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/), then PagerDuty's [incident response guide](https://response.pagerduty.com/).
11. [12-Factor Agents](https://github.com/humanlayer/12-factor-agents) and the OWASP LLM Top 10, once you're building with AI.

## Worth reading, not copied here

These are paid, or have no reuse license I could confirm, so search will not find them. [guides.json](guides.json) says why each is on the list.

- [Designing Data-Intensive Applications](https://dataintensive.net/) (paid)
- [Operating Systems: Three Easy Pieces](https://pages.cs.wisc.edu/~remzi/OSTEP/)
- [Building Secure and Reliable Systems](https://google.github.io/building-secure-and-reliable-systems/raw/toc.html)
- [Security Engineering](https://www.cl.cam.ac.uk/archive/rja14/book.html)
- [PortSwigger Web Security Academy](https://portswigger.net/web-security)
- [Use The Index, Luke](https://use-the-index-luke.com/)
- [Amazon Builders' Library](https://aws.amazon.com/builders-library/)
- [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)
- [Crafting Interpreters](https://craftinginterpreters.com/)
