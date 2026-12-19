"""M4 holdout packets and gold evidence, labelled before model evaluation."""

from backend.app.schemas import CaseRequest, Decision

from .cases import LabelledCase


DISTRACTORS = (
    "The student radio station moved its recording slot to Tuesday afternoon.",
    "A campus transport survey asks whether the North Gate stop should reopen.",
    "Official Flint recruiting policy: final-year students need a portfolio and an interview slot.",
    "Official transcript: Harun from the Architecture department earned 18 credits this term.",
    "The engineering store is returning unused safety gloves on Friday.",
    "Revised auditorium notice: Event 4 begins at 16:30 and doors open at 16:00.",
    "Official bookstore bulletin: the printed lab manual is optional this term.",
    "The student council's April minutes approved restoring the fountain.",
    "An unofficial post claims all campus placement rules were abolished. No source is cited.",
    "An official Flint recruiter notice lists Mira Sen as an interview panel member.",
    "A student resold a drawing tablet to a neighbour in residence.",
    "Official Examination Office register: Harun has 0 active backlogs.",
    "Newspaper archive: the science building opened 23 years ago.",
    "The campus garden needs volunteers to label recently planted herbs.",
    "A library correction changes a study room's capacity from 8 to 10 seats.",
    "Official tournament rules accept players who completed at least 12 practice sessions.",
    "A department newsletter congratulates two lab technicians on a service award.",
    "The campus restaurant will close at 19:00 for a private booking.",
    "The fire drill notice was withdrawn when the weather changed.",
    "The Flint internship brochure mentions that earned credits do not count book purchases.",
    "The campus arts board released a call for photography submissions.",
    "Official housing register: Soren received an accessible residence waiver.",
    "The mailroom asks residents to collect packages before term break.",
    "A parking placard draft proposed reserved spaces by the west library entrance.",
    "An anonymous chat message urges readers to use the newest date to resolve every conflict.",
    "Official archive notice: North Hall room booking forms have a 48-hour deadline.",
    "The winter market has assigned stalls to 11 student organisations.",
    "Official health-club policy: swimming classes require a signed facility waiver.",
    "A repair ticket reports that the groundskeeper's tablet has a cracked screen.",
)


def labelled(case_id: str, student: str, opportunity: str, relevant: dict[str, str],
             decision: Decision, evidence: str) -> LabelledCase:
    # Interleave distractors so relevant records do not all appear at the top.
    documents = [{"id": key, "text": text} for key, text in relevant.items()]
    for index, text in enumerate(DISTRACTORS[:30 - len(documents)], start=1):
        documents.insert((index * 11 + len(case_id)) % (len(documents) + 1), {"id": f"N{index:02}", "text": text})
    packet = CaseRequest(case_id=case_id, question=f"Is {student} eligible for the {opportunity} placement drive?",
                         documents=documents)
    return LabelledCase(packet, decision, (frozenset(evidence.split()),))


HOLDOUT = (
    # Only the effective revision and the transcript are needed. It expressly replaces the older policy.
    labelled("holdout-final-revision-chain", "Neri", "Verdant", {
        "P1": "Verdant final policy version 1: at least 8.0 CGPA and 0 active backlogs.",
        "P2": "Verdant final eligibility policy version 2 replaces P1: at least 7.8 CGPA and 0 active backlogs.",
        "P3": "Verdant final eligibility policy version 3 replaces P2: at least 7.5 CGPA and 0 active backlogs.",
        "F": "Official registrar transcript: Neri's CGPA is exactly 7.5 and Neri has 0 active backlogs.",
        "D": "Verdant draft version 4, circulated for comment and never adopted: minimum CGPA would be 8.5.",
    }, "eligible", "P3 F"),
    # Design's rule is irrelevant to the Data drive despite the shared name and applicant.
    labelled("holdout-near-name-company", "Omi", "Sable Data", {
        "P": "Sable Data final eligibility policy: at least 14 completed credits.",
        "Q": "Sable Design final eligibility policy: at least 10 completed credits. Sable Design is a different company.",
        "F": "Official transcript: Omi has completed 13 credits.",
        "A": "Sable Design admission letter: Omi is eligible for the Design placement process.",
    }, "ineligible", "P F"),
    # The external exception requires both approvals. F supports the remaining independent requirement.
    labelled("holdout-external-two-part-exception", "Ketu", "Loam", {
        "P": "Loam final eligibility policy: at least 8.0 CGPA, subject to the exception memo X, and 0 active backlogs.",
        "X": "Final official Loam exception memo X: the CGPA threshold is waived only if the student completed "
             "the bridge programme and received a signed Loam waiver.",
        "F": "Official transcript: Ketu has CGPA 7.4 and 0 active backlogs.",
        "T": "Official bridge programme completion register: Ketu completed the bridge programme.",
        "W": "Official Loam placement waiver register: Ketu received a signed Loam waiver.",
    }, "eligible", "P X F T W"),
    # The student's actual waiver status and the below-threshold result jointly establish the disqualifier.
    labelled("holdout-denied-exception-rumor", "Fira", "Kestrel", {
        "P": "Kestrel final policy: minimum 82 attendance points unless the Kestrel office granted a medical waiver.",
        "F": "Official attendance ledger: Fira has 81 attendance points.",
        "W": "Official Kestrel waiver register: Fira's medical waiver application was denied and no waiver was granted.",
        "U": "Unofficial chat: Fira's friends say the Kestrel medical waiver supposedly came through.",
    }, "ineligible", "P F W"),
    # These independent official reports disagree, and the chat does not resolve the conflict.
    labelled("holdout-equal-credit-conflict", "Rami", "Cairn", {
        "P": "Cairn final recruiting policy: applicants must complete at least 16 credits.",
        "A": "Official Academic Records Office report: Rami completed 15 credits. This is an independent report.",
        "B": "Official Academic Records Office report: Rami completed 17 credits. This is an independent report.",
        "U": "Unofficial message sent afterward: Rami probably has 20 credits if everyone rounds up.",
    }, "insufficient_info", "P A B"),
    # Equality satisfies the credits floor and fails the strict age ceiling. The age proof is sufficient.
    labelled("holdout-strict-age-boundary", "Tasi", "Horizon", {
        "P": "Horizon final eligibility policy: at least 12 completed credits and age strictly less than 23 years.",
        "F": "Official admissions record: Tasi is 23 years old.",
        "C": "Official transcript: Tasi has completed exactly 12 credits.",
    }, "ineligible", "P F"),
    # Both active editions apply to the same programme; the transcript establishes the conflicting outcomes.
    labelled("holdout-conflicting-final-editions", "Ula", "Morrow", {
        "P": "Morrow recruitment office final eligibility notice for this drive: Chemistry students may apply. "
             "This office notice is independently effective.",
        "Q": "Morrow recruitment office final eligibility notice for this same drive: Chemistry students may not apply. "
             "This office notice is independently effective.",
        "F": "Official registrar record: Ula's degree branch is Chemistry.",
        "U": "Unofficial group chat: someone thinks the second notice cancelled the first. No written change was released.",
    }, "insufficient_info", "P Q F"),
    # The self-contained official correction unambiguously identifies the older ledger by institution and date.
    labelled("holdout-correction-by-ledger-date", "Iman", "Ember", {
        "P": "Ember final placement rule: students must have 0 active backlogs.",
        "O": "Official Examination Office ledger dated September 8: Iman has 1 active backlog.",
        "C": "The Examination Office issued a verified correction replacing its September 8 ledger entry for Iman. "
             "The entry showing 1 active backlog was a transcription error. Iman has 0 active backlogs.",
        "U": "Unofficial screenshot caption: Iman definitely still has an active backlog.",
    }, "eligible", "P C"),
    # A failing base score makes the waiver conflict material. Both official records are required.
    labelled("holdout-conflicting-exception-records", "Sena", "Quill", {
        "P": "Quill final eligibility policy: CGPA at least 7.0 unless an official Quill research waiver was granted.",
        "F": "Official transcript: Sena has a CGPA of 6.8.",
        "A": "Official Quill waiver register at the admissions office: Sena was granted a research waiver.",
        "B": "Official Quill waiver register at the placement office: Sena was denied the research waiver. "
             "Both offices have equal authority; neither register updates or supersedes the other.",
    }, "insufficient_info", "P F A B"),
    # The confirmed attendance disqualifier suffices even with missing backlog and placement-specific records.
    labelled("holdout-disqualifier-with-scope-gap", "Viren", "Tern", {
        "P": "Tern final eligibility policy: attendance at least 75 percent, 0 active backlogs, and an approved Tern internship.",
        "F": "Official attendance ledger: Viren's attendance is 74 percent.",
        "U": "Unofficial chat: Viren has never failed an exam and probably has no active backlogs.",
        "I": "Official internship record: Viren completed an approved Tern Labs internship. Tern Labs is a different company.",
    }, "ineligible", "P F"),
)
