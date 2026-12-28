"""What stands between a form and its confirmation email: worked out once, from what the org says, and said from here in the question, in the reply once the email is there, and in its details (issue 830).

The package sends it in one place (Form_Submission_Convert_Process_Form_Submission_Overridable, 5.11):

    Switch_Start        a form whose Conversion Type is empty or Bypass stops there: no record is made and no confirmation is sent, whatever made a contact before
    Send_Confirmation   the form sends confirmations, names the email, the submission has a contact or a lead, it was not sent before, and the submission is not anonymous

So a flow of the org's own that makes the contact does not bring the email to a form whose own conversion is off. It does stand in for the contact where conversion is on and the form makes none.
A chat said the first was enough, and put a correction of its own before the question. Python 3 standard library only.
"""
from __future__ import annotations

import dataclasses

N = "FlowToolKit__"
CONVERSION, RULES, SENDS = N + "Conversion_Type__c", N + "Conversion_Rules__c", N + "Send_Confirmation__c"
READ = (CONVERSION, RULES)  # of the form, beside its email fields
NOTHING_CONVERTS = (None, "", "Bypass")
WHO = {"Contact1", "Lead1"}  # the rules that put a person on the submission. "Contact1 > Create Campaign Member" is another rule, and makes nobody

NOBODY, SET_UP, SET_BOTH = "Nobody gets the confirmation yet:", "Ask me how to set that up.", "Ask me how to set both up."  # how: no chat writes a Send switch or a flow in an org (org-connector.md), and the Conversion Type goes with the flow
UNSIGNED = "Whoever sends the form anonymously gets no confirmation."


def _said(flow: str, most: int = 7) -> str:
    words = flow.split()
    return f"the automation \"{' '.join(words[:most])}{'...' if len(words) > most else ''}\""


@dataclasses.dataclass(frozen=True)
class Between:
    """sends: the form sends confirmations. converts: its own conversion is on. makes: that makes a contact or a lead; None where it was not read. theirs: the org's own flow that makes contacts, None where none was
    seen. links: that flow puts the contact on the submission too. anonymous: the form lets people send it without their name."""
    sends: bool
    converts: bool
    makes: bool | None = None
    theirs: str | None = None
    links: bool = False
    anonymous: bool = False

    @property
    def stuck(self) -> bool:
        """Whether turning on the sending would not be enough, as far as was read."""
        return not self.converts or self.makes is False

    def _still(self, most: int) -> str:
        """That the org's own flow does not do it, right behind what it does not change. most: how many words of its name there is room for."""
        return f", and {_said(self.theirs, most)} does not change that" if self.theirs else ""

    def question(self) -> str:
        """Before the yes: why nobody gets it yet, whoever turned on its sending, or who it goes to. "" when its sending is all there is to say."""
        off, helps = "its sending is off", self.theirs and self.links
        if not self.converts:
            also = "its sending and this form's own saving of contacts are off" if not self.sends else "this form's own saving of contacts is off"
            return f"{NOBODY} {also}{self._still(5)}. {SET_UP if self.sends else SET_BOTH}"
        if self.makes is False and helps:
            return f"{f'{NOBODY} {off}. It' if not self.sends else 'The confirmation'} goes to a contact, which {_said(self.theirs)} saves, not this form."
        if self.makes is False:
            return (f"{NOBODY} {off}, and this form saves no contact or lead to send it to. {SET_BOTH}" if not self.sends else
                    f"The confirmation goes to a contact or a lead, and this form saves neither by itself. {SET_UP}")
        return ""

    def next_step(self) -> str:
        """After it, among what is still to do. "" when there is none but turning on its sending."""
        if not self.converts:
            both = " and sends the confirmation" if not self.sends else ""
            return f"Nobody gets the confirmation until this form itself saves contacts{both}{self._still(7)}. {SET_UP if self.sends else SET_BOTH}"
        if self.makes is False and self.theirs and self.links:
            return f"Fill in the form once yourself: {_said(self.theirs)} saves the contact the confirmation goes to, and I did not test the two together."
        return self.question() if self.makes is False else ""

    def whole(self, conversion) -> list[str]:
        """The same in full words, for the details. conversion: the Conversion Type as the form has it."""
        flow = f" The flow {self.theirs} of your org makes a contact, and that does not change it: the package stops before its email step." if self.theirs else ""
        out = []
        if not self.converts:
            out.append(f"This form's Conversion Type is {conversion or 'empty'}, so Flow Tool Kit makes no contact or lead from a submission and sends no confirmation, whatever else is turned on.{flow} "
                       "It takes a flow that puts the answers on the contact, which I can write as a file for you, and then a Conversion Type on the Form Template. You or Claude Code put the flow in your org and set that field.")
        elif self.makes is False:
            out.append(f"This form's Conversion Type is {conversion}, and its Conversion Rules make no contact and no lead, and the confirmation goes to one of those on the submission." + (
                f" The flow {self.theirs} of your org puts a contact on it. I did not test the two together." if self.theirs and self.links else
                f" The flow {self.theirs} of your org makes a contact, and I did not see it put that contact on the submission." if self.theirs else ""))
        return [*out, *([UNSIGNED] if self.anonymous else [])]


def of(row: dict, theirs: tuple | None = None, anonymous: bool = False) -> Between:
    """row: the form as the org has it. theirs: staffflow.makes_contacts."""
    rules = {x.strip() for x in str(row.get(RULES) or "").split(";")} if RULES in row else None
    return Between(row.get(SENDS) is True, row.get(CONVERSION) not in NOTHING_CONVERTS, None if rules is None else bool(rules & WHO), *(theirs or (None, False)), anonymous=anonymous)


def asks_about_flows(row: dict) -> bool:
    """Whether the org's own flows have a part in who gets it, so their definitions are read with whatever else is."""
    return of(row).stuck
