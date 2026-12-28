"""What a person who runs a camp or a garden calls each setting of a page and of a form (issue 830). Adding a page asked them to say yes to `its header title from nothing to "{{$Page Label}}"` and to
`its stage mode layout from nothing to "Display Template Header"`. A setting's own name, a value only the software knows and a merge field stand in no question, whichever change brings them.

    CALLED          the words for a setting that holds words or a number of theirs
    say(...)        the whole clause for a switch, a choice from a list, and what is code
    in_words(...)   a text of theirs, each merge field in it said as what it shows
    Tops            what each page shows at its top, in one line for all of them

Python 3 standard library only.
"""
from __future__ import annotations

import re

import writtenform  # the shared folder is on the path: chatbuild puts it there

N = "FlowToolKit__"
CALLED = {
    "Page_Label": "name", "Page_Title": "title", "Header_Title": "title", "Header_Subtitle": "subtitle", "Header_Kicker": "small line above the title", "Header_Lead": "text under the title",
    "Header_Text": "note under the title", "Header_Footer": "line below the title", "Header_Tags": "small labels by the title", "Header_Icon_Name": "icon", "Description": "description", "Details": "text",
    "Page_Footer": "text at the foot of the page", "Button_Label": "button", "Estimated_Time": "time in minutes", "Form_Banner_Image": "banner picture", "Form_Tile_Image": "small picture",
    "Form_Template_Subtitle": "subtitle", "Submit_Button_Label": "button that sends it", "Confirmation_Page_Label": "name of the thank-you page", "Confirmation_Page_Message": "thank-you message",
    "Review_Page_Label": "name of the review page", "Review_Page_Subtitle": "line on the review page", "Review_Page_Button_Label": "button that opens the review", "Offline_Message": "message when it is closed",
    "Email_Template_Body_Confirmation": "words of the confirmation email", "Template_Header_Text": "text at the top", "Template_Footer_Text": "text at the bottom", "Logo_Alt_Text_Override": "words that describe the logo",
    "Save_Rule_Message": "message when it cannot be saved", "Start_Date": "day it opens", "Close_Date": "day it closes", "Results_Target_Score": "target score", "FormConfigJSON": "questions and settings",
    "Conditional_Logic": "rule for when it shows", "Style_Overrides": "colors and styles", "FormQualifiedApiName": "form component", "FormQualifiedApiName_Header": "banner component", "Enable_Delete_Action": "Remove button on each row", "Enable_New_Action": "button for one more row",
    "Component_Section_Text": "text", "Min": "fewest rows", "Max": "most rows", "Divider_Title": "words on the line", "Divider_Subtitle": "small words on the line"}
# On, and off
SWITCHES = {
    "Show_Header": ("it shows its title at the top", "it no longer shows its title at the top"), "Hide": ("nobody sees it from now on", "people see it from now on"), "Is_Optional": ("people can skip it", "people cannot skip it"),
    "Auto_Save": ("answers are saved when people leave it", "answers are no longer saved when people leave it"), "Do_Not_Print": ("it is left out of the PDF", "it is in the PDF"),
    "Stages_Mode": ("people go through it step by step, and see how far they are", "it no longer shows how far people are"), "Hide_Stage_Indicator": ("it no longer shows how far people are", "it shows how far people are"),
    "Non_Linear_Navigation": ("people can jump from page to page", "people go through the pages in order"), "Allow_Save_Progress": ("people can save it and finish later", "people can no longer save it and finish later"),
    "Send_Save_Progress_Email": ("whoever saves it gets an email with the way back", "whoever saves it gets no email"), "Enable_Autosave": ("answers are saved while people type", "answers are no longer saved while people type"),
    "Enable_Review_Screen": ("people check their answers before they send it", "people no longer check their answers before they send it"),
    "Attach_PDF_Confirmation": ("the confirmation email brings a PDF of the answers", "the confirmation email brings no PDF"), "Send_Confirmation": ("it sends a confirmation email", "it sends no confirmation email"),
    "IsActive": ("it opens", "it closes"), "Payment_Required": ("people have to pay before they can send it", "people can send it without paying"), "Skip_Confirmation_Page": ("no thank-you page follows it", "a thank-you page follows it"),
    "Enable_Form_Analytics": ("visits to it are counted", "visits to it are no longer counted"), "Skip_Prefill": ("it starts empty", "it starts with what is known of the person"),
    **{f"Update_Most_Confident_{x}": (f"it updates the {x.lower()} that fits best", f"it no longer updates the {x.lower()} that fits best") for x in ("Account", "Contact", "Lead")}}
# {a setting with a list of choices: (its words, {the choice: its words})}
CHOICES = {
    "Buttons_Position": ("its buttons are", {"Docked": "always in view at the bottom of the screen", "Footer": "at the bottom of the page", "Standard": "under the last question"}),
    "Button_Alignment": ("its buttons are", {"start": "on the left", "center": "in the middle", "end": "on the right", "spread": "spread from left to right", "space": "spread from left to right"}),
    "Stage_Indicator_Type": ("how far people are shows as", {"vertical": "a list of the pages", "base": "dots", "path": "a bar", "footer base": "dots at the bottom", "footer path": "a bar at the bottom"}),
    "Autosave_Mode": ("answers are saved", {"Upon Change": "at every change", "Every 10 Seconds": "every 10 seconds", "Every 30 Seconds": "every 30 seconds"}),
    "Visibility": ("it is for", {"Both": "everybody", "Internal Only": "people who sign in", "External Only": "people who do not work for you"}),
    "Default_Owner": ("answers belong to", {"User": "whoever fills it in", "Template Owner": "the owner of the form", "Campaign Owner": "the owner of the campaign"})}
_RECORDS = "what it makes from the answers"
_LAID, _FILLED = "how its title is laid out", "what is filled in for people"
# What is code, whatever it holds: only that it changes
CODE = {
    "Header_Style": _LAID, "Header_Tags_Position": _LAID, "Header_Text_Variant": _LAID, "Header_Top_Margin": "the space around its title", "Header_Bottom_Margin": "the space around its title", "Stage_Mode_Layout": "what shows beside each step",
    "Header_Display": _LAID, "Header_Divider_Style": _LAID, "Top_Margin": "the space above it", "Bottom_Margin": "the space below it", "Section_Frame": "the frame around it", "Message_Variant": "its color", "Component_Type": "what kind of section it is",
    "Section_Tag": _RECORDS, "Add_to_Account": _RECORDS, "Add_to_Campaign": _RECORDS, "Survey_Section": "how its answers are counted", "Display_As_Alert": "how it is read out by a screen reader", "Form_Banner_Image_URL": "its banner picture",
    "Position": "its place", "SortPosition": "its place", "Enable_Clone_Action": "the button that copies a row", "Enable_Edit_Action": "the button that opens a row", "editModalReturnOnSelect": "how a row opens",
    "Theme": "its theme", "Style_Sheet": "its look", "FormQualifiedApiName_Header": "its banner", "FormQualifiedApiName_Footer": "its foot", "Logo_Override": "its logo", "Logo": "its logo", "Logo_Alt_Text": "the words that describe the logo",
    "Prefill_Flow_Api_Name": _FILLED, "Prefill_Template": _FILLED, "Prefill_Values": _FILLED, "URL_Parameter_Mapping": "what its link fills in", "Payment_Conditions": "who has to pay", "Save_Rule_Conditions": "when it can be saved",
    "Nullable_Fields": "which answers can be emptied", "Recipients_Confirmation_Email": "who gets the confirmation email", "Action": "what runs when people leave it", "Trigger_Listener_Name": "what runs when people leave it",
    "Email_Template_Name_Confirmation": "the confirmation email", "Email_Template_Name_Resume_Form": "the email with the way back", "Email_Template_Name_Saved": "the email for whoever saves it", "Email_Template_Name_Start_Form": "the email that invites people",
    "Web_Form_Site_URL": "the page it is on", "Price_Book": "its prices", "SourceId": "its own key", "ExternalId": "its own key", "Data_Conversion_Tag_s": _RECORDS, "Conversion_Rules": _RECORDS, "Conversion_Type": _RECORDS}
RECORDS = re.compile(r"_(?:Record_Type|Matching_Rules)$|^Conversion_(?:Map_Flow|Rule$)")
# A family of settings that say one thing between them
KINDS = ((re.compile(r"^(?:Table_)?(?:New|Edit|Clone|Delete)_Action_"), "the words of its buttons"), (re.compile(r"^(?:Table|Repeater)_"), "how its rows are laid out"), (re.compile(r"^Divider_"), "the line above it"),
         (re.compile(r"FormQualifiedApiName$|^FlowApiName|^lwc|^Form_Component$|^is[A-Z]|^Field_Set_"), "what it shows"))
SPACING = ("Top_Margin", "Bottom_Margin")  # the plugin works these out again when what is beside a section changes
# Of a question: the settings a person knows. Any other is how it is shown
ASKED = {"required": "whether it has to be answered", "readOnly": "whether it can be changed", "customLabel": "its words", "customLabelLong": "its words", "Label": "its words", "Label_Rich_Text": "its words",
         "helpText": "its help text", "helpTextLong": "its help text", "picklistOptionOverrides": "its choices", "widthLarge": "its width", "widthMedium": "its width", "widthSmall": "its width", "position": "its place",
         "fieldName": "the field it fills in", "placeholder": "the example words in it", "placeholderLong": "the example words in it", "customValidationMessage": "the message when an answer is not right",
         "formatAlertMessage": "the message when an answer is not right", "min": "the least it takes", "max": "the most it takes"}
ASKED_CODE = {"conditionalLogic": "when it shows", "displayType": "when it shows", "helpTextDisplay": "where its help text shows", "picklistOptionSettings": "how its choices are named", "picklistOptionLabels": "how its choices are named",
              **{f"{x}{y}": "the days it takes" for x in ("min", "max") for y in ("DateType", "Days", "BeforeAfter")}}
MERGE = re.compile(r"\{\{\s*([^{}]*?)\s*\}\}")
SHOWS = {"Page.Page_Label": "the page's name", "Page.Number": "its number", "Page.Count": "how many there are", "Page.Description": "the page's description", "Page.Estimated_Time": "how many", "Template.Name": "the form's name"}
CODED = re.compile(r"slds-\S+|[a-z]+(?:[A-Z][a-z]*)+|\w+__[a-z]+|\w+(?:_\w+)+")  # a value that is one of the software's own words


def bare(key: str) -> str:
    return re.sub(r"__c$", "", str(key).removeprefix("*__").removeprefix(N))


def spaced(name: str) -> str:
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).replace("_", " ").strip().lower()


def called(key: str) -> str:
    """A setting's name, in words."""
    return CALLED.get(bare(key)) or spaced(bare(key))


def blank(value) -> bool:
    return value is None or isinstance(value, str) and not value.strip()


def _merged(match) -> str:
    of, _, name = match[1].lstrip("$").rpartition(".")
    return SHOWS.get(f"{of}.{bare(name)}") or f"{ {'Page': 'the page', 'Template': 'the form'}.get(of, 'the person') }'s {spaced(bare(name))}"


def in_words(text: str) -> str:
    """The text, in quotes, each merge field said as what it shows; one that is nothing else is not in quotes."""
    whole = MERGE.fullmatch(text.strip())
    return _merged(whole) if whole else '"' + MERGE.sub(lambda m: f"({_merged(m)})", text) + '"'


def say(key: str, was, now) -> str | None:
    """The whole clause for a setting that holds no words of theirs, or None: then its name, and its value from and to."""
    name = bare(key)
    if name in SWITCHES:
        return SWITCHES[name][now not in (True, "true", 1)]
    if name in CHOICES:
        lead, words = CHOICES[name]
        return f"{lead} {words[now]}" if now in words else f"{lead.rsplit(' ', 1)[0]} another way"
    if name in CODE or RECORDS.search(name):
        return f"{CODE.get(name, _RECORDS)} changes"
    if name not in CALLED and (kind := next((words for find, words in KINDS if find.search(name)), None)):
        return f"{kind} changes"
    if name == "Conditional_Logic":
        return f"its {called(key)} {'added' if blank(was) else 'taken off' if blank(now) else 'changed'}"
    if name == "Button_Label" and blank(was) and not blank(now):
        return f"its button says {in_words(str(now))}"
    return f"its {called(key)} changes" if any(isinstance(x, str) and CODED.fullmatch(x.strip()) for x in (was, now)) and name not in CALLED else None


def of_question(key: str) -> tuple[str, bool]:
    """(what a setting of a question is called, whether its values are words or a number a person knows)."""
    return (ASKED[key], True) if key in ASKED else (ASKED_CODE.get(key, "how it is shown"), False)


class Tops:
    """What the pages show at their top, which the plugin fills in on a form of two pages or more: one line for all of them, in the place of three settings on each."""
    PARTS = {"Header_Title": (writtenform.PAGE_LABEL, "its name"), "Header_Kicker": (writtenform.PAGE_OF, "its number"), "Header_Lead": (writtenform.PAGE_DESCRIPTION, "its description"),
             "Header_Tags": (writtenform.PAGE_TIME, "about how many minutes it takes")}
    WITH = ("Header_Style", "Show_Header")  # how the same few words are laid out

    def __init__(self):
        self.pages: dict = {}

    def takes(self, page: str, key: str, was, now, whole: dict) -> bool:
        """Whether this one is said here. page: what it is called. whole: the page as it is written."""
        name, title = bare(key), whole.get(N + "Header_Title__c") or whole.get("Header_Title__c")
        if name in self.PARTS and {was if not blank(was) else None, now if not blank(now) else None} == {None, self.PARTS[name][0]}:
            self.pages.setdefault(page, {})[name] = not blank(now)
            return True
        return name in self.WITH and title == writtenform.PAGE_LABEL and now in (True, writtenform.STACKED)

    def lines(self, every: int) -> list[str]:
        """every: how many of the form's pages stay."""
        out = []
        for shows in (True, False):
            of = {p: [n for n in self.PARTS if x.get(n) is shows] for p, x in self.pages.items()}
            of = {p: x for p, x in of.items() if x}
            if of:
                parts = [self.PARTS[n][1] for n in self.PARTS if any(n in x for x in of.values())]
                who = "each page" if len(of) >= every else " and of ".join(of)
                out.append(f"The top of {who} {'now shows' if shows else 'no longer shows'} {parts[0] if len(parts) == 1 else ', '.join(parts[:-1]) + ' and ' + parts[-1]}")
        return out
