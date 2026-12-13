# 03 — Hackathon Rules, Regulations and Submission Requirements

Source: official rules at https://qnx.devpost.com/rules and the schedule at https://qnx.devpost.com/details/dates, both read in full on 11 Dec 2026 [V]. The Devpost overview, resources and gallery pages returned HTTP 403 [U]. The rules state they prevail over other hackathon material (§11.4).

## Key dates (rules §1)
| Item | Time |
|---|---|
| Submissions | 2 Nov 2026 11:00 AM ET → **15 Dec 2026 2:00 PM ET = 16 Dec 2026 00:30 IST** |
| Judging and public voting | 15 Jan 2027 10:00 AM ET → 29 Jan 2027 5:00 PM ET |
| Winners announced | about 4 Feb 2027, 2:00 PM ET |
| **Team internal freeze** | **15 Dec 2026, 18:00 IST** (6.5 h buffer) |

## Sponsor and administrator (§2)
Sponsor: BlackBerry Ltd (Waterloo, Canada). Administrator: Devpost, Inc.

## Eligibility (§3)
- Individuals 18 or older, teams of eligible individuals, or organisations. A team appoints one **Representative** who submits.
- **Excluded:** residents of places where US or local law prohibits participation, including Brazil, Russia, Crimea, Cuba, Iran, North Korea and comprehensively OFAC-sanctioned places. India is not named [I, not legal advice].
- Also excluded: sponsor/admin employees and families, judges and their employers, and anyone with a conflict of interest.
- Projects built with sponsor funding, contract or commercial licence are ineligible (§4).
- Winners must pass identity verification and complete tax forms (W-8BEN for non-US) within 10 business days (§8).

## What the project must be (§4)
- Working software that runs on or targets **QNX 8.0 (QNX Everywhere)**, either an app/driver/library/component on any QNX-supported target **including QEMU**, or a host tool supporting QNX 8.0 development.
- **New** between 2 Nov and 15 Dec 2026, or significantly updated in that period. Demo Recorder: new repo, created now.
- Must install and run consistently and work as shown in the video and description.
- Third-party SDKs, APIs and data used only under their licences.

## Category (§4)
Pick **one**. Ours: **Robotics & Medical**, "real-time applications where timing, safety, or reliability is critical".
The other categories: Automotive & Mobility; Low-level Software (QNX DDK drivers); Developer Tooling & Host Tools; Open-Source Contribution & Ports (needs a new non-fork repo).

## Submission requirements (§4)
- [ ] Public repo on GitHub, GitLab or Bitbucket with **all source, assets and instructions**.
- [ ] **Open-source licence file**, detectable and shown in the repo's About section (we use Apache-2.0).
- [ ] The repo must show the project **genuinely builds for or runs on QNX 8.0**, not just mention it.
- [ ] Build and run instructions stating the **QNX version, target (QEMU x86_64) and toolchain** (qcc / SDP 8.0).
- [ ] Text description of features and functionality.
- [ ] **Video under 3 minutes**, public on **YouTube**, showing the project running on its target. **No third-party trademarks or copyrighted music** without permission.
- [ ] **Evidence of QNX use**: name the QNX-specific files, functions, APIs, outputs and demo moments in the description.
- [ ] Codelab bonus: the URL of a tutorial **authored during the submission period**, teaching a task on/for QNX 8.0, in the dedicated form field.
- [ ] English.

## Testing access (§4)
- Free, unrestricted access for judging until judging ends. Judges may judge **only from the text, images and video**.
- Commit sample outputs so judges can verify without a QNX licence. `traceprinter` itself needs a licence [V].

## Intellectual property (§4, §7)
- The submission must be the entrant's original work and must not infringe anyone's rights.
- Open source may be used if licences are followed **and our software enhances and builds on it**.
- The sponsor gets a licence to use the entry for judging, and may promote it for 3 years.

## Multiple entries and prize stacking (§4, §8)
- More than one entry only if each is "unique and substantially different". We submit **one**.
- A project can win **one Overall prize, one Bonus prize and one Community Choice prize**.

## Prizes (§8)
| Prize | Award |
|---|---|
| Grand Prize | $10,000 + Code the Future podcast + coffee chat with QNX CEO John Wall |
| Best of each category (5) | $4,000 + coffee chat with a QNX senior executive |
| Category runner-up (5) | $2,000 |
| Honorable Mentions (3) | $1,000 |
| Best Codelab / Tutorial (bonus) | $3,500 |
| Best use of QNX-specific Technologies (bonus) | $3,500 |
| Community Choice | Blog/social feature + QNX swag |

## Judging (§6)
- **Stage 1, pass/fail:** fits the theme and reasonably uses the required SDK (QNX 8.0).
- **Stage 2, four equally weighted criteria:**
  1. **Technological Implementation:** how well built, and how effectively it uses QNX 8.0; real engineering, working, non-trivial.
  2. **Design:** a complete, coherent product experience, not just a proof of concept.
  3. **Potential Impact:** a credible, specific case for a real problem in a market QNX serves, and why a real-time foundation like QNX is right for it.
  4. **Innovation & AI Creativity:** a creative, non-obvious use of QNX and genuine understanding of the problem space.
- Ties go to the higher score on criterion 1, then 2, and so on.
- Judging may use expert panels, peer review or **automated AI-driven analysis**, so make the README and Devpost text explicit and machine-readable.
- **QNX-specific bonus:** the most creative, impactful or sophisticated use of native message passing, resource managers, microkernel architecture, startup/boot customisation, real-time services or security policies.

## Community voting (§6)
One vote per person. No vote manipulation, multiple emails or paying for votes, or the entry is disqualified. Share organically only.

## After the deadline (§5)
No changes to the submission, except sponsor-approved fixes for infringing, private or inappropriate material. You may keep updating the portfolio project page.

## Things that would disqualify us
- No real QNX 8.0 build/run evidence in the repo.
- Video over 3 minutes, not public, or containing copyrighted music.
- No licence file.
- Late submission.
- Vote manipulation.
- Copying another entry's code.

## QNX Everywhere licence (separate from the rules)
QNX SDP 8.0 is free for **non-commercial** use with a myQNX account. The licence can take up to 1 hour to appear [V, qnx.software]. Do not use it commercially.
