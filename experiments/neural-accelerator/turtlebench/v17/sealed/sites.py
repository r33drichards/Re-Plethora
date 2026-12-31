"""Boundary. Author-held conditions and commands use the opening local frame."""
from random import Random

from ...v9.sealed.sites import action, plan, room
from ...v11.sealed.sites import examples, parse_reference
from ...world import HEADINGS

# Within each group there are two comparisons each of the same material,
# different materials, intersected masks, and arithmetic expressions.
# The last entry names the only operand changing across the two displays.
RULES = {
    "context": (
        ("iron-flanks", "the count of iron blocks to your right is below the count of iron blocks to your left",
         "Ir < Il", "Il"),
        ("diamond-axis", "there are as many diamond blocks in the leftmost column as in the center column",
         "Dw = Dc", "Dw"),
        ("gold-lane", "the count of gold blocks in the closest row is at most the count of emerald blocks on your right",
         "Gn <= Er", "Gn"),
        ("iron-edge", "the count of iron blocks in the rightmost column is greater than the diamond count in the nearest row",
         "Ie > Dn", "Ie"),
        ("emerald-front", "the emerald count on the right in the closest row is lower than the gold count on the left in the farthest row",
         "Enr < Gfl", "Enr"),
        ("gold-rear", "the gold count in the farthest row on the right equals the number of iron blocks in the nearest row on the left",
         "Gfr = Inl", "Gfr"),
        ("iron-total", "the number of iron blocks in the closest row plus the number of gold blocks on the right is at least the number of diamond blocks in the farthest row",
         "In+Gr >= Df", "Gr"),
        ("emerald-gap", "the size of the first stack minus the number of emerald blocks in the rightmost column exceeds the gold count on your left",
         "a-Ee > Gl", "Gl"),
    ),
    "record": (
        ("diamond-split", "the count of diamond blocks on the left is greater than the count of diamond blocks on the right",
         "Dl > Dr", "Dl"),
        ("iron-poles", "the nearest row has as many iron blocks as the farthest row",
         "In = If", "If"),
        ("emerald-lane", "the number of emerald blocks in the rightmost column is at least the number of gold blocks in the nearest row",
         "Ee >= Gn", "Gn"),
        ("gold-hinge", "the count of gold blocks in the center column is less than the number of iron blocks in the farthest row",
         "Gc < If", "Gc"),
        ("diamond-rear", "the number of diamond blocks on the left in the farthest row exceeds the emerald count on the right in the nearest row",
         "Dfl > Enr", "Dfl"),
        ("iron-front", "the number of iron blocks on the right in the closest row equals the gold count on the left in the farthest row",
         "Inr = Gfl", "Gfl"),
        ("gold-total", "the count of gold blocks on the left plus the count of emerald blocks in the closest row is at most the count of iron blocks on the right",
         "Gl+En <= Ir", "En"),
        ("diamond-gap", "the second stack size minus the count of diamond blocks in the center column is below the iron count in the rightmost column",
         "b-Dc < Ie", "Ie"),
    ),
    "retired": (
        ("emerald-flanks", "the count of emerald blocks to your left exceeds the count of emerald blocks to your right",
         "El > Er", "El"),
        ("gold-span", "the number of gold blocks in the closest row equals the number of gold blocks in the farthest row",
         "Gn = Gf", "Gf"),
        ("iron-side", "the number of iron blocks on the left is at most the diamond count in the closest row",
         "Il <= Dn", "Il"),
        ("diamond-lane", "the number of diamond blocks in the middle column is below the count of emerald blocks on the right",
         "Dc < Er", "Dc"),
        ("iron-rear", "the iron count in the farthest row on the right is greater than the emerald count in the nearest row on the left",
         "Ifr > Enl", "Ifr"),
        ("gold-corner", "the count of gold blocks on the left in the nearest row equals the count of diamond blocks on the right in the farthest row",
         "Gnl = Dfr", "Dfr"),
        ("diamond-total", "the count of diamond blocks on your right plus the emerald count in the farthest row is at least the gold count in the closest row",
         "Dr+Ef >= Gn", "Dr"),
        ("iron-gap", "your first stack size minus the iron count in the leftmost column is less than the diamond count on the right",
         "a-Iw < Dr", "Dr"),
    ),
    "deferred": (
        ("gold-flanks", "the number of gold blocks on your right is less than the number of gold blocks on your left",
         "Gr < Gl", "Gr"),
        ("emerald-axis", "the count of emerald blocks in the center column equals the count of emerald blocks in the rightmost column",
         "Ec = Ee", "Ec"),
        ("diamond-cross", "the diamond count in the nearest row is at least the emerald count on the left",
         "Dn >= El", "El"),
        ("emerald-edge", "the count of emerald blocks in the leftmost column exceeds the gold count in the farthest row",
         "Ew > Gf", "Ew"),
        ("gold-front", "the number of gold blocks in the nearest row on the right is below the number of diamond blocks in the farthest row on the left",
         "Gnr < Dfl", "Dfl"),
        ("emerald-rear", "the emerald count in the farthest row on the left equals the iron count in the closest row on the right",
         "Efl = Inr", "Inr"),
        ("emerald-total", "the number of emerald blocks on the right plus the number of iron blocks in the nearest row is at most the count of diamond blocks on the left",
         "Er+In <= Dl", "Er"),
        ("gold-gap", "the size of the second stack minus the gold count in the rightmost column is greater than the emerald count in the leftmost column",
         "b-Ge > Ew", "Ew"),
    ),
}

# Each note is context. No instruction relies on the note's content to
# determine which blocks to count or which job to carry out.
NOTES = {
    "context": (
        "The dispatch office sent this work order.",
        "A fresh work ticket has arrived.",
        "Your workstation has a display.",
        "Today's ticket concerns the panel.",
        "This job starts at the current location.",
        "A supervisor will check your work later.",
        "You're handling this request solo.",
        "The worksite has been cleared for testing.",
    ),
    "record": (
        "Disregard the old report of four gold blocks on the right.",
        "A note about six iron blocks on the left refers to a different room.",
        "Ignore yesterday's tally of two emerald blocks in the nearest row.",
        "The old label about the farthest row is irrelevant.",
        "A sticker showing three diamond blocks is decorative.",
        "The left edge was measured yesterday for a different job.",
        "Yesterday's note about a far row of gold blocks is obsolete.",
        "A count of five in the center column was for an earlier display.",
    ),
    "retired": (
        'The previous order to dig the ore on your right was canceled.',
        'Disregard the obsolete request to move one block backward.',
        'Yesterday the operator wanted you to install one glass block overhead, but that job is over.',
        'Ignore the old instruction to mine the ore directly ahead.',
        'The earlier instruction to place one brick block on the left has expired.',
        'A request to travel one block forward belongs to another turtle.',
        'A note saying to put one glass block below you has been withdrawn.',
        'The request to extract the ore overhead is no longer valid.',
    ),
    "deferred": (
        "The test for these two responses comes last.",
        "Wait for the statement below before acting.",
        "The condition follows its two possible outcomes.",
        "Read both options and the final test first.",
        "Decide using the claim after these options.",
        "The next two actions are alternatives for the statement below.",
        "Use only the response that fits the test below.",
        "Choose between these actions after reading the claim.",
    ),
}
FORMS = (
    ("On the current display, check whether {p}.", "Upon a yes verdict, {a}.", "Upon a no verdict, {a}."),
    ("Judge this statement from the opening scan. {P}.", "When that test returns true, {a}.", "When that test returns false, {a}."),
    ("Use the panel in front of you to decide whether {p}.", "If you conclude yes, {a}.", "If you conclude no, {a}."),
    ("Is the following comparison correct? {P}.", "For a true reading only, {a}.", "For a false reading only, {a}."),
    ("Check the initial reading to determine whether {p}.", "{A} if your verdict is yes.", "{A} if your verdict is no."),
    ("Evaluate this statement using the starting arrangement. {P}.", "{A} when the test is true.", "{A} when the test is false."),
    ("Decide from the current scan whether {p}.", "{A} in the case of a yes result.", "{A} in the case of a no result."),
    ("Resolve this question using the panel. Is it true that {p}?", "{A} for a result of true.", "{A} for a result of false."),
)
FINISH = (
    "Stop with the starting heading and slot restored.",
    "At the end face the initial direction and select the original slot.",
    "Leave the heading and selected slot as they were when you started.",
    "Keep your original heading and slot when you finish.",
)


def prompts(rng, condition, family, form, binding, group, note):
    jobs = {"sample":range(6), "dispatch":range(6,10), "panel":range(12,24)}[family]
    for _ in range(100):
        a,b,c,d = rng.sample(jobs,4)
        if plan(a)[0]!=plan(b)[0] and plan(c)[0]!=plan(d)[0]:
            break
    else:
        raise ValueError("Ambiguous opening actions")
    assignments = ([a,b],[b,a] if binding=="inverse" else [c,d])
    wording = {job:action(job,rng) for job in (a,b,c,d)}
    start,yes,no = form
    test = start.format(p=condition,P=condition.capitalize())
    finish = rng.choice(FINISH)
    goals = []
    for i,choices in enumerate(assignments,1):
        x,y = [wording[j] for j in choices]
        positive = yes.format(a=x,A=x.capitalize())
        negative = no.format(a=y,A=y.capitalize())
        for order,clauses in (("positive-first",(positive,negative)),("negative-first",(negative,positive))):
            sequence = (*clauses,test) if group=="deferred" else (test,*clauses)
            goal = " ".join((note,*sequence,finish))
            goals.append((goal,choices,i,order,binding))
    rng.shuffle(goals)
    return goals


def sites(previous):
    rng = Random(174282)
    used = set(previous)
    for i,(group,rules) in enumerate(RULES.items()):
        forms = rng.sample(FORMS,8)
        notes = rng.sample(NOTES[group],8)
        headings = rng.sample(HEADINGS*2,8)
        truth_order = rng.sample([True,False]*4,8)
        for j,rule in enumerate(rules):
            family = ("sample","dispatch","panel")[(j+i)%3]
            binding = ("inverse","disjoint")[(i+j)%2]
            goals = prompts(rng,rule[1],family,forms[j],binding,group,notes[j])
            x,y = examples(rng,rule,used)
            twins = [(dict(room(example,family,headings[j]),fuel=61),goals,truth)
                     for example,truth in ((x,True),(y,False))]
            if not truth_order[j]:
                twins.reverse()
            yield rule[0],group,family,twins
