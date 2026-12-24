"""Whether an answer with a yes in it also holds a no, a condition or a change (issue 723).

A yes used to be taken only when every word of it was known, so each everyday word nobody had listed ("to right after Plot size") refused a clear yes,
release after release. This looks for the opposite. An answer is a yes when it has an affirmative and nothing in it is evidence against it:

    a no, an exception, a condition, a doubt, a later time, a question, somebody else's words
    a request that contradicts the list: another place, name, number, state or thing than the list says

A word it does not know is never evidence, and neither is a statement it cannot place. What it does find it gives back as the person typed it, so the
chat asks about those words alone. chatbuild.why_not is the one door: every script that reads a yes goes through it. What the list says is read by
restates.py. Python 3 standard library only.
"""
from __future__ import annotations

import itertools
import json
import re

import refusals
import restates
from restates import CLASSES, NEUTRAL, NOUNS, NUMBERS, OWN, SPOTS, STATES, said, stem

_NAME = "\ue001"  # covers each letter of a name of the question's own, in an answer as it is looked at
# ---------------------------------------------------------------- an affirmative
A_YES = re.compile(r"\b(?:yes+|yep|yeah|yup)\b")

# ---------------------------------------------------------------- said beside a yes, and about nothing: taken out first, since some hold a "no" or a "when"
MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
DAYS = "monday|tuesday|wednesday|thursday|friday|saturday|sunday"
_DONE = r"(?:done|finished|ready|built|live|complete|completed|there|up|in place|over)"
_TELL = r"(?:just )?(?:please )?(?:let me know|tell me|ping me|show me|shout|give me a shout|send me (?:the|a) link)"
POLITE = re.compile("|".join((
    r"</?\w+>",
    r"\b(?:(?:thanks|thank you|grateful|(?:i |we )?(?:really |do )?appreciate(?: you)?)(?: so much| very much| again| a lot)?(?: for)?|for) (?:(?:asking|checking)(?: (?:with )?(?:me|us|in))? first|asking|checking|double[- ]checking|laying|explaining|listing|showing|taking|being|waiting|doing|making|getting|putting|helping|going|"
    r"your|the (?:quick|detail|clear|list|care|help|explanation|work|update|patience|heads)\w*|all (?:the|your|this)|this\b(?= (?:list|summary|help|work))|how careful)\b(?:(?!\b(?:but|except|not|no|and|if|please|yes|nothing|unless|however|so)\b)[^.,;!?\n])*",
    rf"\b(?:i|we)(?:'m| am|'re| are)? (?:hereby )?(?:give|giving)(?: you)? (?:my|our|the) (?:full )?{refusals._AN_OK}\b", r"\b(?:i'm|we're|i am|we are) saying yes\b", restates.ASIDE.pattern,
    r"\b(?:just |exactly |precisely )*(?:as|like|the way|what|which|that|how) (?:you|we|i)(?:'ve| have| had)?(?: just| already| both)? (?:described|describe|said|say|listed|list|proposed|propose|suggested|"
    r"suggest|planned|explained|wrote|outlined|laid (?:it |that |them )?out|put it|showed|shown|mentioned|discussed|agreed|have it|have them|asked for|asked|wanted|want|meant)\b",
    r"\b(?:just |exactly )*as (?:described|listed|proposed|planned|suggested|discussed|agreed|shown|outlined|written|explained|above|is|it is|they are|it stands)\b", r"\bi (?:already )?said\b",
    r"\byou(?:'ve| have)?(?: just)? (?:listed|described|proposed|suggested|outlined|mentioned|named)\b",
    r"\b(?:no|not a) (?:problem|problems|worries|doubt|doubts|objection|objections|complaints|issues|notes|questions|concerns|need to ask(?: me)?(?: again)?|(?:other |further |more )?changes(?: needed| from me)?|"
    r"edits(?: needed| from me)?)\b(?: (?:with|from|on|about) (?:me|us|my side|our side|it|that|this))?", r"\bno,? (?:that's|it's|this is|it is|that is) (?:great|good|perfect|fine|right|correct|all)\b",
    r"\bdon't worry\b", r"\bcan't wait\b(?: to see (?:it|this|them))?", r"\bcouldn't be (?:better|happier)\b", r"\bwhy not\b", r"\bnothing (?:more|else|further) (?:to add|from me|needed|to change)\b",
    r"\bnothing to (?:add|change)\b", r"\bwithout (?:any )?(?:changes|change|delay|hesitation|a doubt)\b", r"\b(?:i )?don't (?:have|see|need) any(?: other| more)? (?:changes|questions|problems|issues|concerns)\b",
    r"\bif you (?:would|please|don't mind|can|could|will|like)\b(?=[ .,;!]*(?:$|[.,;!]))", r"\b(?:when|whenever|once|if) you(?:'re| are| can| get| have|'ve got)(?: a)?(?: (?:ready|like|chance|minute|moment|second|time|set))?(?=[ .,;!]*(?:$|[.,;!]))",
    rf"\b{_TELL} (?:when|once|after|as soon as) [^.,;?!]*?\b{_DONE}\b", rf"\b(?:when|once|as soon as) (?:you're|you are|it's|it is|that's|they're) (?:all )?{_DONE}\b,? (?:please )?{_TELL}\b",
    rf"\b{_TELL} (?:how it goes|if [^.,;?!]*?\b(?:need|questions?|problems?|issues?|wrong|fails?|breaks?|stuck|trouble|help)\b[^.,;?!]*)", r"\bas soon as (?:possible|you can)\b", r"\bthe sooner the better\b",
    r"\b(?:good|have a (?:good|great|nice|lovely|wonderful)) (?:morning|afternoon|evening|day|night|one|weekend)\b", r"\b(?:talk|speak|see|chat|thanks)(?: to| with)?(?: you)? (?:soon|later|tomorrow)\b",
    r"\b(?:at first glance|first off|first[- ](?:rate|class)|first thing|last but not least)\b", r"\b(?:the |your )?next steps?\b", r"\bin (?:one|a single) go\b", r"\bthat(?:'s| is) the ones?\b(?= *(?:$|[.,;!]))", r"\bwhenever (?:you like|you want|it suits(?: you)?|suits you|you please)\b", rf"\bhappy (?:{DAYS}|new year|holidays?|weekend)\b",
    r"\b(?:(?:so |really |very )?(?:looking forward|excited|eager|keen|happy|glad|pleased|ready|delighted|thrilled)|can't wait) to (?:see|seeing|use|using|try|trying|have|having|get|getting|share|sharing|start|starting|be)\b(?: (?:it|this|that|them|going|started|the (?:form|result|page|emails?)|using (?:it|this)))?(?: (?:live|in action|working))?",
    r"\beasy to (?:follow|read|use|understand|fill in|fill out|navigate)\b", r"\bfind (?:it|this|that) (?:very |so |really )?(?:easy|useful|helpful|simple|clear)\b", r"\bi wouldn't change (?:a thing|anything|a word)\b", r"\bnothing(?:'s| is)? missing\b", r"\b(?:not an issue|none from (?:me|us))\b", r"\bship it\b",
    r"\b(?:this|it|that)(?:'ll| will| can)? (?:finally |now )?replaces? (?:our|the|an?|all) (?:\w+ )*?(?:paper|spreadsheets?|pdf|old)\b(?: (?:forms?|one|version|process|way|we had|we have))*", r"\b(?:now|finally),? (?:we|they|i) can (?:now |finally )?stop \w+ing [\w' ]+|\b(?:we|they|i) can (?:now|finally) stop \w+ing [\w' ]+",
    rf"\b(?:looks?|sounds?|seems?|reads?|makes?|feels?|is|are|works?) (?:(?:very|really|so|all|perfectly|just|quite|absolutely|total|perfect|complete) )*(?:good|great|fine|right|correct|perfect|sense|clear|lovely|ok|okay|well|excellent|brilliant|wonderful|spot on|fantastic) (?:to|for|by|with) (?:me|us|all of us|everyone here)\b",
    r"\b(?:don't|no need to) (?:wait|hold back|hesitate|ask|check|worry)(?: (?:for (?:me|us)|again|me|us|first|any longer|on (?:me|us)))*\b", r"\bcouldn't (?:ask for|want|wish for) (?:anything )?(?:more|better)\b", r"\b(?:just |exactly )?what (?:we|i) (?:were|was|are|'re|am) (?:after|looking for|hoping for|picturing|thinking of)\b",
    r"\b(?:of course|indeed|spot on|bang on|(?:carry|crack|press) on(?= *(?:$|[.,;!]))|fire away|full steam ahead|onwards?|green light(?: from (?:me|us))?|thumbs up(?: from (?:me|us))?|pls|plz|alright|positively|naturally|pretty please|short and sweet|(?:much|really|greatly) appreciated|permission granted|(?:really |so |very much )?looking forward to (?:it|this|that|them)|(?:start|begin|build|go)(?: right| straight)? (?:now|away)|(?:start|begin|go) whenever you (?:like|want|can)|(?:you|we) (?:can|may) (?:proceed|continue|go on|start|begin)|for real|(?:let's )?(?:roll|get rolling)(?= *(?:$|[.,;!]))|all systems go|go for launch|be my guest|(?:i |we )?sign off on (?:it|this|that|these|all of (?:it|this))|the answer is(?= yes)|(?:everything|it|it all|all of it)(?:'s| is| are) (?:all )?there|don't let me stop you|what are you waiting for|(?:we|i)(?:'ve| have)? waited long enough|each of (?:those|these|them)|(?:sorry|apologies) for (?:the|my) (?:\w+ )?(?:delay|reply|wait|answer|silence))\b",  # partner-clean: allow R4
    r"\bthe (?:first|only) time (?=[^.,;!?]*\b(?:sense|clear|easy|good|seen|understood|works?)\b)|\bfirst time (?=i've|we've)", r"\b(?:right )?this (?:very |exact )?(?:minute|second|instant)\b", r"\b(?:at (?:long )?last|(?<!all )at once|pronto|(?:as )?quick(?:ly)? as you can|in full|in its entirety|no time like the present|once (?:again|more)(?=,? (?:thanks|thank))|(?<=thank you )once (?:more|again)|(?<=thanks )once (?:more|again))\b",
    r"\b(?:(?:all|just|exactly) )?(?:as|how|the way) (?:it|that|this|they|everything) should(?: all)?(?: be| look)?(?= *(?:$|[.,;!]))",
    r"\bwhat (?:you|you've|you have) (?:have |got |listed |showed |shown |wrote |written |proposed |described |put )?(?:there |here |above )?(?:is|looks|sounds|seems) (?:all |just |exactly |about )?(?:right|fine|good|correct|great|perfect|ok|okay|accurate)(?= *(?:$|[.,;!]))",
    r"\b(?:nothing would (?:make|please) me (?:happier|more)|music to my ears|(?:best|great|good|wonderful|lovely) news(?: all (?:day|week|year)| today)?|(?:good|great) (?:call|thinking|stuff)|(?:\d+|ten) out of (?:\d+|ten)|(?:five|\d) stars?|(?:two )?thumbs up|everything(?:'s| is) in order|you can (?:start|begin)|(?:please )?begin(?= *(?:$|[.,;!]|now|please))|please start(?= *(?:$|[.,;!]|now))|(?:please )?take it from here|roger that|why yes)\b",
    r"\b(?:(?:stick|sticking|go|going) (?:to|with)|follow(?:ing)?|according to|(?:as )?per|keep to) (?:the |your |that |this )?(?:plan|list)(?= *(?:$|[.,;!]|please|and\b))",
    rf"\bit (?:only |just )?took (?:me|us|them)(?: so long| a while| {refusals._COUNT} {refusals._SIZE}{refusals._UNIT})?(?: to \w+(?: it all| it| this| that)?)?", rf"\b(?:i|we)(?:'ve| have) (?:been at (?:this|it)|waited)(?: for)? {refusals._COUNT} {refusals._SIZE}{refusals._UNIT}(?: for (?:this|it|that))?\b",
    rf"\b(?:this |it )?(?:will |would )?saves? (?:me|us|them|everyone) (?:about )?{refusals._COUNT} {refusals._SIZE}{refusals._UNIT}(?: (?:a|per|each|every) {refusals._UNIT})?\b", rf"\b{refusals._COUNT} {refusals._SIZE}{refusals._UNIT} ago\b", refusals.COURTESY.pattern,
    r"\bhow (?:it|this|they) should (?:be|work|look|read|go)\b", r"\bin advance\b", r"\bconsider it (?:approved|done|agreed|settled|a deal)\b", r"\b(?:and )?(?:(?:i'll be|i'm|we're|i am|we are) )?(?:here |around |available )*if you need (?:me|us|anything|more|help)(?: else)?\b", r"\bdouble[- ]checked\b",
    rf"\byou have (?:my|our) (?:\w+ )?{refusals._AN_OK}\b", r"\b(?:you )?(?:read|reads) my mind\b", r"\b(?:100|110|one hundred|a hundred|one thousand|1000) ?(?:%|percent\b|per cent\b)", r"\b(?:hope|had|have|having) (?:\w+ ){0,3}(?:weekend|holiday|break|evening|morning)\b",
    r"\b(?:thanks|thank you|appreciate you|appreciate|grateful)(?: so much| very much| again| a lot)? (?:for )?(?:(?:asking|checking)(?: (?:with )?(?:me|us|in))? first|asking|checking|double[- ]checking|laying|explaining|listing|showing|taking|being|waiting|doing|making|getting|putting|helping|going|your|the|all|this|that|how)\b(?:(?!\b(?:but|except|not|no|and|if|please|yes|nothing|unless|however|so)\b)[^.,;!?\n])*",
    r"\b(?:i|we|they|everyone|everybody|(?:the|my|our) \w+)(?:'ve| have| has) (?:all )?been (?:waiting for|wanting|hoping for|asking for|looking forward to|dreaming of|needing) (?:this|it|that|one|something like (?:this|it|that)|these|them)\b(?: for (?:so long|ages|years|months|weeks|a long time|a while|\w+ (?:years|months|weeks)))?",
    r"\b(?:i|we|(?:the|my|our) \w+)(?:'ve| have)? (?:already |just |also )?(?:showed|shown|shared|presented|sent|forwarded|read|explained|passed|ran) (?:it|this|that|them|the (?:list|form|plan|canvas|design|names)) (?:all )?(?:to|with|past|by|around) (?:the |my |our |a )?(?:whole |program |board )?\w+",
    r"\b(?:is|are) (?:also )?(?:exactly |just )?(?:what|how) (?:we|i|they) (?:all |always |already )?(?:call|say|use|need|want|know|had in mind)(?: (?:it|them|that))?\b",
    r"\b(?:a |the )?(?:big |firm |huge |clear |definite |resounding )*(?:yes|approval|go[- ]ahead) from (?:me|us|both of us|all of us|everyone here|(?:my|our) (?:side|end|team)|the (?:whole )?team)\b",  # partner-clean: allow R4
    r"\bconsider (?:this|it) (?:as )?(?:a yes|my (?:yes|approval|ok|okay|go[- ]ahead|consent|permission))\b",  # partner-clean: allow R4
)), re.I)
# "Can you build it, please?" asks for it: the question mark is the politeness
MAY_YOU = re.compile(r"(?:^|(?<=[.,;!] ))(?:and )?(?:can|could|would|will) you (?=(?:please |just )*(?:go ahead|do|build|create|make|update|apply|add|save|change|deploy)\b)([^?.;!]*)\?", re.I)

# ---------------------------------------------------------------- the evidence that is words of its own
A_NO = r"no|not|never|none|nobody|nothing|neither|nor|cannot|cant|dont|wont|\w+n't|stop|cancel|hold (?:off|on)|hold|wait|abort|pause|undo|skip|scrap|forget|minus|without|nope|nah|never mind"
SIGNS = (
    ("a no", re.compile(rf"\b(?:{A_NO})\b", re.I)),
    ("a change", re.compile(r"\b(?:but|except|excluding|instead|rather|unless|only|other than|apart from|aside from|however|although|though)\b", re.I)),
    ("a change", re.compile(r"\b(?:the|an?|that|this|my|our) (?:(?:other|different|wrong|previous|old|second|third|last|first|next) (?!page\b.{0,3}looks)\w+)|\banother\b|\bfirst\b|\bor (?:reuse|use|build|make|create|keep|leave|put|not)\b|\bother \w+s\b|\b(?:one|some|most|half|part|few)(?<!every one)(?<!each one)(?<!single one) of\b", re.I)),
    # what the first two miss on a question whose own list holds the word ("Other", "check", "ask", "everything": issue 748)
    ("a change", re.compile(r"\bsome other \w+|\b(?:quarters?|thirds?|percent|per cent) of\b|\bun-\w+|\bnot (?:everything|all|every)\b|\b(?:pick|choose) (?:one|any|some|whichever|either)\b|"
                           r"\bno (?:more|further) than\b", re.I)),
    ("a condition", re.compile(r"\b(?:double|triple|spell|cross|sense|fact)[- ]?check\b", re.I)),
    ("a condition", re.compile(r"\b(?:if|until|till|whether|once|provided|providing|assuming|as long as|so long as|depending|in case|whenever|when|before|after|as soon as|subject to)\b", re.I)),
    ("a doubt", re.compile(r"\b(?:maybe|perhaps|probably|possibly|might|(?:i|we) guess|(?:i|we) suppose|hopefully|unsure|mostly|almost|so far|for now|whatever|as if|in theory|in principle|(?:good|great|fine|nice|works?|perfect|ok|okay) on paper|"
                           r"(?:do|does) what you think|(?:it|that|this) (?:will|would|could) be a yes|or no)\b|\bi think\b(?= so\b|\s*(?:[.,;!]|$))", re.I)),
    ("a later time", re.compile(rf"\b(?:later|tomorrow|tonight|soon|yet|(?:{DAYS})s?|next (?:week|month|year|quarter|time|sprint)|(?:in|on|by|this|until) (?:the )?(?:{MONTHS})|(?:in|this|by|for) (?:the |this )?(?:morning|afternoon|evening)|"
                                r"in (?:an?|a few|half an?|a couple of|\w+) (?:minutes?|mins?|hours?|days?|weeks?|months?|while|bit|seconds?))\b", re.I)),
    ("a question", re.compile(r"\?|\bwhat happens\b(?! \w+ed\b)|\b(?:quick|one|another|a) question\b|\b(?:what|how) about\b|(?:^|(?<=[.,;!\n] ))(?:and )?(?:should|is|are|was|were|does|did|has|have|can|could|would|will) (?:the|it|that|this|these|those|we|i|you|they|my|our|all)\b|(?:^|(?<=[.,;!\n] ))(?:and )?do (?:you|we|i|they)\b", re.I)),
    ("somebody else's words", re.compile(r"^\s*>|\b(?:says|tells|told)\b|\b(?<!i )(?<!you )(?<!we )said\b|\b(?<!\bi )(?<!\bwe )(?<!\bus )say (?:yes|that|i)\b|\btype yes\b|\brecord (?:this|that|it|as|a)\b|\btreat \w+|\bignore\b|\bthe answer (?:is|to)\b|"
                                         r"\bis what i\b|--\w+", re.I)),
)
AGAINST = re.compile(r"[\U0001F44E\U0001F6D1\u274C\u270B\U0001F6AB\u26D4\U0001F914]")  # a picture that says no, stop or hm
# A word for an org, or for the state of a thing, that the question does not say itself
KINDS_OF_ORG = re.compile(r"\b(?:production|prod|live org|sandbox|uat|staging)\b", re.I)
STATUS = re.compile(r"\b(?:as|make|making|keep|keeping|set|leave|save|publish|put)\b[^.,;]*?\b(?:drafts?|inactive|active|public|private|hidden|published|unpublished|live)\b", re.I)
NEARBY = re.compile(r"\b(?:outside|near|next to|besides) (?!that\b|this\b|it\b)[\w\ue001]+", re.I)

# ---------------------------------------------------------------- the evidence that is a request the list does not hold
# Verbs that ask for something in themselves. Others (get, take, keep, make, go, have) are in too many everyday phrases: they count only with a thing the list has
ASKS_FOR = set("""move moving shift shifting relocate add adding include including insert create creating introduce rename renaming renamed relabel relabeling reword rewording call remove removing drop
    dropping delete deleting change changing update updating switch switching swap swapping replace replacing adjust adjusting assign assigning assigned give giving given turn build deploy""".split())
OTHER = set("""publish publishing send sending email emailing activate activating deactivate enable disable open opening share sharing install upload uploading overwrite archive revert copy copying clone duplicate translate
    hide hiding unhide merge split combine shorten lengthen resize recolor test migrate schedule notify invite unpublish export import""".split())
WIDE = re.compile(r"\b(?:all|every|full|more|any|everyone|everybody|anyone|everything)\b", re.I)
# Ordinary words for what a list holds, and for how a thing is done: about nothing in particular
LOOSE = set("""change changes edit edits update updates it that this them these those thing things everything all both work job list lot whole entire way magic happen time them now
    one ones whole same rest together part parts piece bits stuff form""".split())
HOW = set("""right just exactly directly immediately straight precisely simply really very quite totally absolutely definitely certainly also too please thanks thank now then ok okay yes yeah yep yup sure great good
    perfect nice lovely awesome cool fine basically actually again already even kindly quickly fast gladly happily nicely carefully properly correctly neatly well completely fully new brand sounds looks excellent wonderful
    fantastic amazing cheers happy glad correct agreed confirmed ahead hey hi hello so""".split())
STATED = re.compile(r"\b(?:is|are|comes?|goes|stays?|gets?|works?|has|have|looks?|will)\b", re.I)  # it says how something is, and asks for nothing
SPOT = set("spot place position there where here slot location".split())
KINDS = {**NOUNS, **{w: w.removesuffix("s") for w in ("flow", "flows", "email", "emails", "template", "templates", "record", "records", "report", "reports", "group", "groups")}}
CHANGES = "\nWhat changes on the form"  # a question about a form that is there
_WORD = re.compile(r"[^\W_]+(?:['\u2019_][^\W_]+)*")


def _blank(text: str, at: int, end: int, by: str = " ") -> str:
    return text[:at] + by * (end - at) + text[end:]


class Answer:
    """An answer as it is looked at. words: as typed; plain: less what is only polite; seen: that, with every name of the question's own covered. All the same length."""

    def __init__(self, words: str, names: list, question: str):
        self.words = words.replace("\u2019", "'").replace("\u2018", "'")
        self.question = re.sub(r"\s+", " ", question.replace("\u2019", "'")).casefold()
        self.typed_question = question.replace("\u2019", "'")
        self.plain = self.words
        found = MAY_YOU.search(self.plain)
        while found:
            self.plain = _blank(_blank(self.plain, found.end() - 1, found.end()), found.start(), found.start(1))
            found = MAY_YOU.search(self.plain)
        if CHANGES not in question:  # there is no form yet that could stay as it is
            for m in re.finditer(r"\b(?:don't|do not|no need to) change (?:anything|a thing|it|any of it|a word)\b", self.plain, re.I):
                self.plain = _blank(self.plain, m.start(), m.end())
        self.names = {}  # {where one of the question's names starts: where it ends}
        covered = opened = self.plain
        for name in names:
            tokens = said(name).split()
            if not tokens or len(tokens) == 1 and len(tokens[0]) < 3:
                continue
            for m in re.finditer(r"(?<![\w'])" + r"[^\w?]+".join(re.escape(t) for t in tokens) + r"(?![\w'])\??", covered, re.I):
                if len(tokens) == 1 and m[0][:1].islower() and re.match(r"\s+(?:me|us|him|her|them|it|everyone|everybody|people)\b", covered[m.end():], re.I):
                    continue  # "email me the list": the act, and not the question called Email
                one = len(tokens) == 1 and (tokens[0] in HOW | LOOSE | NEUTRAL | restates.NEVER or any(p.search(m[0]) for _, p in SIGNS))
                if one and not (m[0][0].isupper() and m.start() and covered[:m.start()].rstrip(" \"\u201c")[-1:] not in ".!"):
                    continue  # "other", in small letters, is the word and not the choice called Other
                end = m.end() - (m[0].endswith("?") and not str(name).rstrip().endswith("?"))  # a question's own mark is part of its name
                covered = _blank(covered, m.start(), end, "\ue001")
                opened = opened if len(tokens) == 1 and m[0].islower() else _blank(opened, m.start(), end, "\ue001")
                self.names[m.start()] = end
        self.covered = covered  # what is polite still in it: "I want Size gone"
        for m in POLITE.finditer(covered):
            if "\ue001" not in m[0]:
                covered, opened, self.plain = _blank(covered, m.start(), m.end()), _blank(opened, m.start(), m.end()), _blank(self.plain, m.start(), m.end())
        self.seen, self.open = covered, opened  # open: with a common word that is a name too ("access", "size") as the word it is

    def upto(self, at: int) -> str:
        """What was typed from here to the end of its clause."""
        end = re.search(r"[.,;!\n](?=\s|$)|$", self.seen[at:])
        return self.words[at:at + end.start()].strip(" .!,;\"\u201c\u201d\n")

    def clauses(self) -> list:
        """[(where it starts, where it ends, what joins it to the one before)]."""
        out, at, joined = [], 0, ""
        for m in re.finditer(r"[.!;:]+(?=\s|$)|\n+|,\s*(?:and\s+|plus\s+|then\s+)?|\s+(?:and|plus|then|&)\s+|\s[-\u2013\u2014]+\s", self.seen):
            out.append((at, m.start(), joined))
            at, joined = m.end(), "and" if re.search(r"and|plus|then|&", m[0]) else m[0].strip()[:1]
        return [x for x in [*out, (at, len(self.seen), joined)] if self.seen[x[0]:x[1]].strip()]


SAME = {"sent": "send", "given": "give", "made": "make", "built": "build", "gets": "get", "got": "get", "anything": "", "anyone": "", "anybody": ""}


def _content(text: str) -> set[str]:
    return {stem(SAME.get(w, w)) for w in said(text).split() if SAME.get(w, w) and w not in NEUTRAL | HOW | {"get", "gets"} and not re.fullmatch(A_NO, w)}


def _says_no_too(answer: Answer, at: int, own: set) -> bool:
    """Whether the question says this "no" itself: "nothing gets sent" beside its "No email is sent."."""
    start = max((m.end() for m in re.finditer(r"[.,;!\n](?=\s)|\band\b", answer.seen[:at])), default=0)
    end = re.search(r"[.,;!\n](?=\s|$)|$", answer.seen[at:])
    clause = answer.plain[start:at + end.start()]
    content = _content(re.sub(r"\b(?:i|we) (?:know|understand|see|get)\b(?: that)?|\b(?:got it|understood|good that|happy that|glad)\b", " ", clause, flags=re.I))
    return len(re.findall(rf"\b(?:{A_NO})\b", clause, re.I)) == 1 and bool(content - {stem(x) for x in own}) and any(re.search(rf"\b(?:{A_NO})\b", x) and content <= _content(x) for x in re.split(r"[.,;:\n]", answer.typed_question.casefold()))


def _signs(answer: Answer, own: set = frozenset()) -> list:
    """[(where, the words, what they are)] of the evidence that needs no list."""
    out = []
    for kind, pattern in SIGNS:
        for m in pattern.finditer(answer.seen):
            if kind == "a no":
                after = re.match(r"\W+((?:(?:the|an?|any|my|our) )?\w+)", answer.seen[m.end():], re.I)
                if after and re.search(rf"\b{re.escape(f'{m[0]} {after[1]}'.casefold())}\b", answer.question) or m[0].casefold() in ("nobody", "nothing") and re.search(rf"to {m[0].casefold()}\b(?!\W+\w)", answer.seen.casefold()) \
                        and f"to {m[0].casefold()}" in answer.question:
                    continue  # the question's own: "and nothing else", "to nobody"
                if re.fullmatch(r"no|not|never|none|nobody|nothing|neither|nor|cannot|cant|dont|wont|\w+n't", m[0], re.I) and _says_no_too(answer, m.start(), own):
                    continue
            if kind == "a condition" and m[0].casefold() in ("after", "before") and re.match(r"\s+(?:(?:the|that|your|our) )?(?:question )?[\"\u201c]?(?:\ue001|(?:\w+ ){1,4}(?:question|field|section|page)\b)", answer.seen[m.end():]):
                continue  # "after Plot size" is a place
            out.append((m.start(), answer.upto(m.start()), kind))
    for m in AGAINST.finditer(answer.words):
        out.append((m.start(), m[0], "a no"))
    for m in KINDS_OF_ORG.finditer(answer.seen):
        if m[0].casefold() not in answer.question:
            out.append((m.start(), answer.upto(m.start()), "another org"))
    for pattern, kind in ((STATUS, "a change"), (NEARBY, "another place")):
        for m in pattern.finditer(answer.seen):
            if "\ue001" in m[0] or said(m[0]).split()[-1] not in said(answer.question).split():
                out.append((m.start(), answer.upto(m.start()), kind))
    for m in re.finditer(r"\bwith (?:full |view |edit |read\b)[^.,;!?]*", answer.seen, re.I):
        if " ".join(w for w in said(m[0]).split() if w not in HOW) not in said(answer.question):
            out.append((m.start(), answer.upto(m.start()), "a change"))
    for m in re.finditer(r"\b\d+ (?:or|and) \w+", answer.seen, re.I):
        if said(m[0]) not in said(answer.question) and re.search(r"(?:more|fewer|less|over|under|above|below|up)$", m[0], re.I):
            out.append((m.start(), answer.upto(m.start()), "a change"))
    for m in re.finditer(r"\bwith ([^.,;!?]+?) (?:handled |treated |done )?(?:as|the way|how) you (?:suggest|propose|recommend)", answer.words, re.I):
        if {stem(w) for w in said(m[1]).split() if w not in NEUTRAL | HOW | {"for"}} - {stem(w) for w in said(answer.question).split()}:
            out.append((m.start(), m[0], "a change"))
    for m in re.finditer(r"\bin (?:\d+|two|three|four|a few|several) (?:steps|parts|goes|stages|phases|rounds|halves|batches)\b", answer.seen, re.I):
        if said(m[0]) not in said(answer.question):
            out.append((m.start(), answer.upto(m.start()), "a change"))
    for m in re.finditer(r"\bpage \d+", answer.seen, re.I):
        if not re.search(rf"\b{said(m[0])}\b", said(answer.question)):
            out.append((m.start(), answer.upto(m.start()), "a change"))
    if re.match(r"\W*(?:say|type|record)\b", answer.words, re.I):
        out.append((0, answer.words.strip(), "somebody else's words"))
    if re.match(r"\W*(?:yeah|yep|yup|oh sure|sure),? right\W*$", answer.words, re.I):
        out.append((0, answer.words.strip(), "a doubt"))
    return out


# ---------------------------------------------------------------- the list, for a clause
class Listed:
    """What the question holds: restates' items, its names, and the question itself as one more thing it proposes (its own verb, kind, place and person)."""

    def __init__(self, state: dict):
        to = state.get("yes_to") or {}
        self.items, self.names, _ = restates.items(state)
        self.question = str((state.get("question") or {}).get("text") or "")
        self.listed = [i for i in self.items if i.listed]
        self.own = {w for v in [*(to.get("do") or []), "do", "go"] for w in v.casefold().split()} | ({"build", "deploy", "make"} if {"create", "add", "make", "build"} & set(to.get("do") or []) else set()) \
            | ({"apply", "save", "make", "change", "do"} if "update" in (to.get("do") or []) else set())
        self.own |= {"grant", "give", "assign", "let", "have"} if {"assign", "give", "grant"} & set(to.get("do") or []) else set()
        self.own -= {"build", "deploy"} if {"assign", "give"} & set(to.get("do") or []) else set()
        self.whole, self.count = bool(state.get("whole")), to.get("count") or 1
        self.called = {said(x) for x in (*(to.get("names") or []), *(to.get("who") or []), *(to.get("what") or []), *(to.get("where") or []))} - {""}
        lines = [re.sub(r"\S*_\S*|\bForm Submission\b", " ", x) for x in self.question.split("\n") if x.startswith("- ") or self.listed and CHANGES in self.question]
        self.kinds = {KINDS[w] for x in (*(to.get("what") or []), *lines) for w in said(x).split() if w in KINDS}
        who = [str(x) for x in to.get("who") or []]
        self.who = {w for x in who for w in ({said(x)} | restates.stems(x))} if who and not re.search(r",| and ", who[0]) else set()  # of one person alone
        self.numbers = {w for w in said(self.question).split() if w.isdigit()} | {str(len(i.choices)) for i in self.items if i.choices} | {str(to.get("count") or 1), "1"}
        self.words = {stem(w) for x in (self.question, *self.names, *self.called) for w in said(x).split()}
        self.stems = {w for x in (*self.names, *self.called) for w in restates.stems(x)} | {w for i in self.items for role in ("head", "to", "frm", "at") for x in getattr(i, role) for w in (x, *restates.stems(x))}

        asks = [i for i in self.items if not i.listed and "question" in i.nouns and i.head]
        self.asked_as = {x: i.subject for i in asks for x in i.to if sum(x in j.to for j in asks) == 1}  # {a field's name: the question that saves on it}
        self.order = self._in_order(state.get("as_planned") or {})
        self.items = [*self.items, *self.order]

    def how_many(self, kind: str | None) -> set[str]:
        """Each number the question gives for a kind of thing, or that its lines count up to."""
        if not kind:
            return {str(self.count)}
        word = KINDS.get(kind.casefold(), kind.casefold().removesuffix("s"))
        lines = [said(x) for x in self.question.split("\n") if x.startswith("- ")]
        said_so = set(re.findall(rf"\b(\d+) (?:\w+ ){{0,2}}{word}s?\b", said(self.question)))
        words = {n for w, n in NUMBERS.items() if re.search(rf"\b{w} (?:\w+ ){{0,2}}{word}s?\b", said(self.question))}
        return said_so | words | {str(self.count), str(sum(bool(re.search(rf"\b{word}\b", x)) for x in lines)), str(sum(bool(re.match(rf"(?:the )?(?:new )?(?:\w+ )?{word}\b", x)) for x in lines))}

    def _in_order(self, plan: dict) -> list:
        """Where each question stands in a section whose order the list changes: two that trade places are each "after" the other's old one."""
        moved = {x for i in self.listed if "move" in i.acts and not i.frm for x in i.at}
        out = []
        for section in (s for p in plan.get("pages") or [] for s in p.get("sections") or []):
            title = said(section.get("Header_Title__c") or section.get("Title__c"))
            labels = [said(f.get("label")) for f in section.get("fields") or []]
            out += [restates.Item(b, {b}, to={"following", a}, at={title}, acts={"move"}, nouns={"question", "field"}, listed=False) for a, b in zip(labels, labels[1:]) if title in moved]
        return out

    def fitting(self, read: dict) -> list:
        """The things the list, or the plan behind it, says that hold all of this. A question goes by its field's name too ("the years gardened question")."""
        by_label = {**read, "head": [self.asked_as.get(x, x) for x in read["head"]], "whole": read["whole"] | {self.asked_as[x] for x in read["head"] if x in self.asked_as}}
        return [i for i in self.items if restates.fits(i, read, True) or restates.fits(i, by_label, True)]


def _only_known(read: dict, listed: Listed) -> tuple[dict, dict]:
    """(the clause less the words nobody knows, those words by role). A name given whole stands for its role: loose words beside it are nothing."""
    out, unknown = dict(read), {}
    for role in ("head", "to", "frm", "at"):
        whole = [x for x in read[role] if x in read["whole"] or x.startswith("page ")]
        spots = [x for x in read[role] if x in ("end", "top", "following")]
        rest = [x for x in read[role] if x not in whole and x not in spots]
        unknown[role] = [x for x in rest if x not in listed.stems and not x.isdigit()]
        out[role] = whole + spots if whole else spots + [x for x in rest if x not in unknown[role]]
    return out, unknown


GOES_ON = r"(?:then |and )*(?:carry|go|move|continue)(?: on)? (?:with|to) (?:the )?(?:access|forms?|rest|next|emails?|who gets it|permission set)\b(?! \w+ (?:to|in|on) )"


# How the list says that one of these gets another name (formchange.lines)
RENAMED = {"form": r"\b(?:its|;) name from\b", "page": r"\bpage label from\b", "section": r"\b(?:header |its |; )title from\b"}


def _request(answer: Answer, listed: Listed, at: int, end: int, joined: str, before: dict) -> bool:
    """Whether this clause asks for something the list does not hold."""
    text = " ".join(answer.plain[at:end].split())
    raw = [(m[0], at + m.start()) for m in _WORD.finditer(answer.plain[at:end])]
    words = [(w, w.casefold(), n, any(s <= n < e for s, e in answer.names.items())) for w, n in raw]
    free = [(w, low, n) for w, low, n, named in words if not named]
    shouted = not re.search(r"[a-z]", answer.words)
    kept = " ".join(w for w, low, _, named in words if named or low not in HOW)
    if not kept:
        return False
    if words[0][1] in listed.own and {w for _, w, _, _ in words[1:]} <= {"everything", "all", "it", "of", "please", *(("both", "them") if listed.count > 1 or listed.whole else ())} | HOW:
        return False  # "apply everything"
    counted = re.fullmatch(r"(?:the |these |those |all )?(\w+) (?:new |custom )?(\w+)", text, re.I)
    if counted and KINDS.get(counted[2].casefold()) in listed.kinds and NUMBERS.get(counted[1].casefold(), counted[1]) == str(listed.count) and listed.count > 1 and counted[2].endswith("s"):
        return False  # "2 fields", all of them
    read = restates._read(kept, listed.names)
    verbs = [low for _, low, _ in free if low in CLASSES or low in ASKS_FOR or low in OTHER or low in listed.own]
    if re.search(r"\bset\b", text, re.I) and re.search(r"\b(?:permission|the|that|this|a|its|new|its own) set\b", text, re.I):
        verbs = [v for v in verbs if v != "set"]  # the thing, not the act
    if re.match(r"(?:(?:please|and|just|so) )*(?:keep|keeping|leave|leaving)\b", text, re.I) and re.search(r"\b(?:off|out)\b", text, re.I) and not {i for i in restates.stems(text)} & {w for i in listed.items for w in i.words("head")}:
        return False  # "keep sending switched off": it says what stays as it is, of nothing on the list
    asks, given_on = [v for v in verbs if v in ASKS_FOR or v in OTHER], False
    if re.match(GOES_ON, text, re.I) and not set(asks) - {"move"}:
        return False  # the steps after this one: each asks its own
    if not verbs and before.get("asks") and (joined == "and" or re.match(r"(?:an?|the|another) ", kept, re.I)) and len(kept.split()) <= 9 and not STATED.search(text) and not restates.TAIL.search(f" {kept.casefold()}"):
        given_on = before["asks"] in listed.own
        asks, verbs = [before["asks"]], [before["asks"]]  # "add the start question and a comments box"
        read = {**read, "verbs": [v for v in verbs if v in CLASSES], "acts": {c for v in verbs for c in CLASSES.get(v, ())}}
    before["asks"] = asks[-1] if asks else None
    if not read["head"] and read["it"] and before.get("about"):
        read["head"].append(before["about"])
        read["whole"].add(before["about"])
    known, unknown = _only_known(read, listed)
    before["about"] = next((x for x in known["head"] if x in read["whole"]), before.get("about"))
    strange = [low for w, low, n in free if low not in HOW | LOOSE | NEUTRAL | SPOT and low not in CLASSES and low not in OTHER and low not in NOUNS and low not in STATES and low not in SPOTS and stem(low) not in listed.words
               and low not in restates.TO | restates.FROM | restates.AT and low not in NUMBERS and not low.isdigit()]
    names = [low for w, low, n in free if w[0].isupper() and low in strange and not shouted and w != "I" and (n != at + len(answer.plain[at:end]) - len(answer.plain[at:end].lstrip()) or joined == "and" and asks)]
    kinds = {NOUNS[low] for _, low, _ in free if low in NOUNS}

    if re.search(r"(?<!\bwe )(?<!\bi )(?<!\bthey )\buse (?!it\b|that\b|this\b|them\b)[^,.;]+? for (?!now\b|this\b|that\b|it\b|me\b|us\b)\w", text, re.I):
        return True  # one that is as listed was taken out before (restates.left_of)
    if not listed.listed and {"change", "update"} & set(asks) and re.search(r"\b(?:names?|labels?|titles?|words|wording|order|colou?rs?|choices?)\b", text, re.I):
        return True  # "change the page name", where the question changes no such thing
    if verbs and not known["head"] and (x := re.search(r"\bthe (\w+) (?:question|field)\b", text, re.I)) and x[1].casefold() in SPOTS:
        return True  # "put the start question on page 2", of a form with no such question
    renames = re.search(r"\b(form|page|section)(?:'s)? (?:name|title|label)s?\b", text, re.I) if listed.listed and {"change", "update"} & set(asks) else None
    if renames and CHANGES in answer.typed_question and not re.search(RENAMED[renames[1].casefold()], answer.typed_question.split(CHANGES, 1)[1]):
        return True  # "change the page name", where the list renames no page
    new = re.search(r"\ban? new (\w+)", text, re.I)
    if new and verbs and new[1].casefold() in KINDS and not {"create", "add", "make", "build"} & (listed.own - {"make", "build"} if "update" in listed.own else listed.own):
        return True  # "make a new form", of one that is updated
    if {"assign", "give"} & listed.own and {"build", "deploy", "create"} & set(asks):
        return True  # giving someone access never starts on a yes to making something
    if re.match(r"just (?:the|those|these) ", text, re.I) and kinds and (listed.whole or listed.kinds - kinds):
        return True  # "just the fields"
    for m in re.finditer(r"\b(\w+) (?:of (?:them|these|those)|(?:new |email |permission )?(fields?|templates?|sets?|flows?|components?|pages?|sections?))\b", text, re.I):
        many = NUMBERS.get(m[1].casefold(), m[1])
        if many == "1" and m[2] and not m[2].endswith("s") and listed.count > 1 and KINDS.get(m[2].casefold()) in {KINDS.get(x) for x in listed.called}:
            return True
        if many.isdigit() and int(many) > 1 and many not in listed.how_many(m[2]):
            return True
    # another number, wherever it stands beside a request or a thing of the list
    numbers = {NUMBERS.get(low, low) for _, low, _ in free if (low in NUMBERS and low != "one") or low.isdigit()}
    if numbers - listed.numbers and (verbs or kinds or known["head"] or known["to"] or known["at"] or re.search(r"\b(?:in|at|for)\b", text, re.I)):
        return True
    # another access than the question's
    access = re.search(r"\baccess to (.+)", text, re.I)
    if access and said(access[1]) not in said(listed.question) and (WIDE.search(access[1]) or strange):
        return True
    # required for optional, whoever it is said of
    if read["states"]:
        found = listed.fitting(known)
        if not known["head"]:
            return not (len(listed.listed) == 1 and found and not unknown["head"])
        return not found or bool(unknown["head"] and not set(known["head"]) & read["whole"]) or len({i.subject for i in found}) > 1 and not set(known["head"]) & read["whole"]
    # a thing the question does not have, asked for by the question's own verb or another
    if names and (verbs or re.match(r"(?:in|on|to|into|at)\b", text, re.I)) and not re.match(r"(?:for|from)\b", text, re.I):
        near = {low: words[k - 1][1] if k else "" for k, (_, low, _, _) in enumerate(words)}
        if any(near[x] not in ("for", "by", "thanks", "from") for x in names):
            return True
    if restates.ON_OFF.search(text) and not {"turn", "switch"} & listed.own:
        return True
    acts = {c for i in listed.items if i.listed for c in i.acts}
    if {"create", "make", "build"} & listed.own and "update" not in listed.own and not (known["head"] or unknown["head"] or strange or kinds - listed.kinds or re.search(r"\b(?:an?|another|more)\b", text, re.I)):
        asks = [v for v in asks if v != "add"]  # "add it", of what the question makes
    if any(v not in listed.own and not CLASSES.get(v, set()) & acts and (stem(v) not in listed.words or v in ASKS_FOR and not listed.listed and v not in said(listed.question).split()) for v in asks):
        return True  # publish, delete, assign: nothing in the question does that
    asked_for = set()  # the kinds of thing a verb here takes: "set the flow up"
    for k, (_, low, _) in enumerate(free):
        if low in asks or low in listed.own or low == "set" and re.search(r"\bup\b", text, re.I):
            after = list(itertools.takewhile(lambda w: w not in ("it", "that", "for", "to", "with", "on", "in", "so"), [x for _, x, _ in free[k + 1:k + 5]]))
            asked_for |= {KINDS[w] for w in after if w in KINDS}
    if given_on:  # "create the field and the permission set"
        asked_for |= {KINDS[w] for _, w, _ in free if w in KINDS}
    if asked_for - listed.kinds or re.match(r"yes (?:to|for) ", text, re.I) and kinds - listed.kinds:
        return True
    if set(verbs) & listed.own and "page" in kinds and any(x.startswith("page ") for x in read["head"]) and not before.get("ahead") and not read["to"]:
        return True  # "Yes, build page 1": a part
    for m in re.finditer(r"\b(in|into|under|at|to|on) ((?:[A-Z][\w'-]*)(?: [A-Z][\w'-]*)*)", "" if shouted else answer.plain[at:end]):
        if (m[1] != "to" or verbs) and said(m[2]) not in said(listed.question) and said(m[2]) not in listed.names and m[2] != "I":
            return True
    quoted = [x for x in OWN.findall(answer.plain[at:end]) if said(x) not in listed.names and said(x) not in listed.called]
    if quoted and verbs:
        return True
    a_new_one = re.search(r"\b(?:a|an) (?:\w+ ){0,3}?\w+", text, re.I)
    if asks or set(verbs) & listed.own:
        if WIDE.search(text) and (kinds - {"form"} or re.search(r"\b(?:everyone|everybody|anyone)\b", text, re.I) or strange) and not listed.fitting(known):
            return True
        named = re.search(r"\b(?:the |a |an |my |our )?((?:[\w']+ )+)(?:question|field|section|page|value|component|set|template|flow|group|object)s?\b", text, re.I)
        if named and [w for w in named[1].casefold().split() if w in strange]:
            return not (set(known["to"]) | set(known["frm"])) & read["whole"] or not listed.fitting(known)
        if a_new_one and strange and not {"head", "to"} & {r for r in ("head", "to") if set(known[r]) & read["whole"]}:
            return True
        if {"give", "assign", "giving", "assigning"} & set(verbs) and (unknown["to"] or known["to"] and not set(known["to"]) & {w for x in listed.called for w in ({x} | restates.stems(x))}):
            return True
    elif re.search(r"\bwith (?:an?|\w+ more) \w+", text, re.I) and strange:
        return True
    where = [r for r in ("head", "to", "frm", "at") if known[r]]
    if {"end", "top"} & {*known["to"], *known["at"]} and not listed.fitting(known):
        return True
    own_words = said(text) and all(said(x) in listed.called or stem(x) in listed.words for x in said(" ".join(known["head"])).split())
    if not verbs and not (read["to"] or read["frm"] or read["at"]):
        # a part of the list alone: "Yes, the years question"
        return bool(known["head"]) and not strange and not before.get("ahead") and bool(set(read["nouns"]) or set(known["head"]) & read["whole"]) and not restates.TAIL.search(f" {kept.casefold()}") \
            and not set(known["head"]) <= listed.called and joined != "" and not answer.names.get(at) == end
    # the list's own things: what is said of them is what the list says, or it is a change
    found = listed.fitting(known)
    if found and not (known["to"] or known["at"] or read["states"]) and set(read["verbs"]) - {"have", "has", "had", "having"} and any(known[x] for x in ("head", "to", "frm", "at", "nouns")) and CHANGES in listed.question and not any(i.listed or any(i is x for x in listed.order) for i in found):
        return True  # it says to do, or to keep, what this list has nothing about: "leave the email label" (issue 748)
    if found:
        if unknown["to"] and not known["to"] and unknown["to"][-1] not in {stem(x) for x in SPOT}:
            return True
        spots = {"end", "top", "following"}
        if unknown["to"] and set(known["to"]) <= spots and unknown["to"][-1] not in {stem(x) for x in SPOT}:
            return True  # "to the end of Contact"
        if "rename" in {c for v in read["verbs"] for c in CLASSES[v]} and unknown["to"] and not set(known["to"]) & read["whole"]:
            return True
        agrees = (set(known["to"]) | set(known["frm"])) & read["whole"]
        if unknown["head"] and not known["head"] and not agrees and asks:
            return bool(set(unknown["head"]) - {stem(x) for x in LOOSE})
        subjects = {i.subject for i in found}
        partly = known["head"] and not set(known["head"]) & read["whole"]
        if partly and not agrees and len(restates._could_be(listed.items, {**known, "nouns": read["nouns"]})) > 1:
            return True
        stays = bool(read["verbs"]) and all("stay" in CLASSES[v] for v in read["verbs"])
        return stays and not (known["to"] or known["at"]) and any(i.listed and i.subject in subjects and i.acts - {"stay", "save"} for i in listed.items)
    if not where:
        return bool(set(asks) - listed.own) and bool(set(unknown["head"] + unknown["to"]) - {stem(x) for x in LOOSE})
    if {"give", "assign"} & listed.own and listed.who and set(verbs) <= listed.own and not strange and not known["head"] and known["to"] and set(known["to"]) <= listed.who:
        return False  # "give it to Fern", where Fern Flowviewer is the one person it goes to
    if set(verbs) & listed.own and own_words and not (known["to"] or known["frm"]) and not (listed.listed or listed.items):
        return False
    if set(verbs) & listed.own and not strange and len(where) < 2 and not (known["to"] or known["frm"]) and CHANGES not in listed.question:
        return False  # the question's own verb, and nothing but its own words
    if set(known["head"]) <= listed.called and set(verbs) & listed.own and len(where) < 2 and not (known["to"] or known["frm"]):
        return False  # the question's own verb and its own thing
    return bool(asks) or bool(verbs) and (len(where) > 1 or any(set(known[r]) & read["whole"] for r in where))


_GOOD = r"(?:good|great|fine|right|correct|perfect|clear|lovely|ok|okay|well|excellent|brilliant|wonderful|fantastic|nice|spot on|ideal|useful|helpful|easy|simple)"
# How the thing itself is, and nothing asked: "Size and Nickname both look right", "those two fields are what we need", "so this will make a real difference for our staff"
PRAISE = re.compile(rf"(?:so |and |because |since )?(?:(?:{_NAME}+|the|this|that|it|they|these|those|both|all|two|three|our|new|\w+s?) ){{1,5}}?(?:is|are|looks?|sounds?|reads?|seems?|will be|works?)(?: (?:all|both|just|really|very|so|exactly|also|and))*(?: {_GOOD})+(?: (?:too|now|as well|to me|for us|for me))?"
                    r"|(?:so |and |because |since )?(?:this|it|that)(?:'ll| will| is going to|'s going to| would) (?:really |definitely |also |all )?(?:make (?:a|such a) (?:\w+ )?(?:difference|improvement)|help|save|be (?:a )?(?:\w+ )?(?:help|relief|improvement|great|good|useful|lovely|perfect|wonderful))\b[\w' ]*", re.I)


WHAT_WE_NEED = re.compile(rf"(?:[\w']+ |{_NAME}+ ){{1,5}}?(?:is|are) (?:also |exactly |just )*(?:what|how) (?:we|i|they) (?:all |always |already )?(?:call|say|use|need|want|know|asked for|had in mind)(?: (?:it|them|that))?(?: too| anyway)?", re.I)
CARRIES_ON = re.compile(r"\b(?:go|carry|move) on (?:with|to)\b[^.;!?]*\b(?:and|,)\s*$", re.I)


def against(state: dict, words: str, whole: str = "") -> list[tuple[str, str]]:
    """[(the words, what they are)] that speak against a yes in this answer, in the order they were typed. words: the answer less every statement the question makes
    itself (restates.left_of), and whole: all of it. None is a yes, when it has an affirmative."""
    listed = Listed(state)
    names = sorted({*listed.names, *listed.called, *[n for n in ((state.get("namespace_check") or {}).get("name"),) if n]}, key=lambda x: -len(str(x)))
    names = [*(x for x in OWN.findall(listed.question)), *names]
    names += [x.strip() for x in re.findall(r"^- (?:New field: )?([^:\n(]{2,80}?)(?:: | \()\w+__c\b", listed.question, re.M)]
    names += [str(f.get("label")) for p in (state.get("as_planned") or {}).get("pages") or [] for s in p.get("sections") or [] for f in s.get("fields") or [] if f.get("label")]
    names = [x for x in names if not all(w in NOUNS or w in LOOSE for w in said(x).split())]  # "page" is a word, never a name
    answer = Answer(words, sorted(dict.fromkeys(names), key=lambda x: (-len(said(x)), not str(x).endswith("?"))), listed.question)
    found, before = _signs(answer, listed.own), {"ahead": bool(restates.GOES_AHEAD.search(words.casefold()) or re.search(r"\b(?:go|carry) on\b", words, re.I))}
    strict = bool({"assign", "give", "grant"} & set((state.get("yes_to") or {}).get("do") or [])) or "(production)" in f"{state.get('org')} {listed.question}"
    found += of_a_class(answer, listed) + puts_it_off(answer, listed)
    several = [x for x in names if x in listed.names or x not in listed.called] if len(listed.listed) > 1 or listed.count > 1 else []
    for m in re.finditer(rf"\byes,? (?:to|for) ({_NAME}+)(?= *(?:$|[.,;!]))", answer.seen, re.I) if several else ():
        found.append((m.start(), answer.upto(m.start()), "a change"))  # "Yes to Nickname", of two
    for m in re.finditer(r"\b(?:again|over|afresh) from (?:the )?(?:start|beginning|top|scratch|zero)\b", answer.words, re.I):
        found.append((m.start(), m[0], "a change"))  # though "start" is a question on the form
    for m in re.finditer(r"\b(?:do|build|make|change|create|update|add) (?:the|my|our) (?!changes?\b|list\b|work\b|whole\b|same\b|rest\b)[^.,;!?]*\band nothing (?:else|more)\b", whole, re.I):
        if said(m[0]) not in said(listed.question):
            found.append((0, m[0], "a change"))  # a part, and nothing else of the list
    if (does := set((state.get("yes_to") or {}).get("do") or [])) & {"give", "grant"} and "assign" not in does:
        found += [(m.start(), answer.upto(m.start()), "a change") for m in re.finditer(r"\bassign(?:ed|ing|s)?\b", answer.words, re.I)]  # assigning a set is another step, with its own question
    if listed.who:
        for m in re.finditer(r"\b(?:every|all|any|the|our|some|other|another|more|both)\w*(?: \w+){0,2}? (?:users?|people|persons?|staff|team|teams|department|departments|office|volunteers|interns|managers?|admins?|colleagues|employees|company|organi[sz]ation|board|group|crowd)\b(?! (?:is|are|was|were|has|have|had|will|can|said|says|agrees?|approved?|loves?|likes?|went|read|looked|knows?|needs?|wants?|met|sat|saw|heard|\w+ed|both|all|just|already)\b)", answer.seen, re.I):
            if re.fullmatch(r"\W*(?:(?:yes|yep|yeah|ok|okay|sure|please|give|assign|grant|it|access|to|for|and|also)\W+)*", answer.seen[:m.start()], re.I):
                found.append((m.start(), m[0], "a change"))  # "Yes, the whole department"
        for m in re.finditer(r"(?:(?:^|\byes|[.,;!]|\bit|\bthat|\baccess|\bset|\bassign|\bgive)\s+)(?:for|to) (?:every|all|any|the|our|some|other|another|more)\w*\b(?<!everything)(?! (?:right|best|time|of (?:it|that|this)|it)\b)[^.,;!]*", answer.seen, re.I):
            if not {w for w in said(m[0]).split()} & {"program", "programme", "help", "work", "job", "good", "team's", "quick", "clear", "list", "detail"}:
                found.append((m.start(), m[0].strip(" ,.;!"), "a change"))
        for m in re.finditer(rf"(?:{_NAME}+|\b(\w+))\W+(?:and|plus|or|&) (?!(?:i|we|she|he|yes|please|thanks|thank|go|do|that|it|give|assign|let)\b)\w+", answer.seen, re.I):
            if not m[1] or m[1].casefold() in listed.who - {stem("access"), "access"}:
                found.append((m.start(), answer.upto(m.start()), "a change"))  # "Fern and the whole team"
    for at, end, joined in answer.clauses():
        earlier = whole.replace("\u2019", "'").partition(answer.words[at:end].strip())[0] if whole and not before.get("asks") else ""
        joined = "and" if re.search(r"\b(?:and|plus)\s*$", earlier, re.I) else joined
        before["asks"] = before.get("asks") or next((w for w in reversed(said(earlier).split()) if w in ASKS_FOR), None)  # "add the start question and a comments box"
        if PRAISE.fullmatch(answer.seen[at:end].strip()) and not re.search(r"\d|\b(?:on|in|to|at|from|into|under)\b(?! (?:me|us)\b)", answer.plain[at:end]) or WHAT_WE_NEED.fullmatch(answer.covered[at:end].strip()):
            continue
        if CARRIES_ON.search(answer.words[:at]) and not set(said(answer.words[at:end]).split()) & ASKS_FOR:
            continue  # "then carry on with access and the form": the later steps, and each asks its own question
        if not any(at <= n < end for n, _, _ in found) and (_request(answer, listed, at, end, joined, before) or acts_on(answer, listed, at, end, strict) or narrows(answer, listed, at, end, strict)):
            clause = answer.words[at:end].strip(" .!,;\"\u201c\u201d\n")
            found.append((at, clause, "a change"))
    out = []
    for n, said_, kind in sorted(found, key=lambda x: (x[0], -len(x[1]))):
        if said_ and not any(said_ in x for x, _ in out):
            out.append((said_, kind))
    return out


# ---------------------------------------------------------------- the evidence that is a word of a class (refusals.py), or an act on something of the question
_OBJECT = frozenset("it that this them these those the a an my our your its his her their any all both each every".split())
_SMALL = frozenset("out off back away up down over aside on in through".split())
_SUBJECT = frozenset("i we they he she you who i've we've they've you've he's she's had have has already just both all finally also never fern".split())
_ASKS_TO = frozenset("to let's lets please and then you can could should would will must shall i'd we'd you'd i'll we'll you'll just also kindly by but or".split())
_LEADS = frozenset("""and then also so please just you i we can could should would will shall must i'd we'd you'd i'll we'll you'll let's lets me us to go ahead yes yep yeah yup ok okay sure now well oh actually kindly want need like
    would'd you're gonna wanna do be""".split())
_WANTS = re.compile(rf"\b(?:want|wants|need|needs|prefer|get|have|like|see) (?:{_NAME}+|it|that|this|them|these|those|the \w+) (?:to be |to get |be )?(\w+(?:ed|en|ne|out|off))\b", re.I)
_HAVE_IT = re.compile(rf"\b(?:want|get|have|like|need|see) (?:(?:{_NAME}+|[\w']+) ){{1,4}}?(\w+)\W*$", re.I)
_NEEDS_DOING = re.compile(rf"(?:{_NAME}+|\bit|\bthat|\bthis|\bthey|\bpage \d+|\bthe \w+) (?:needs?|wants?|could use|deserves?|requires?) (?:a |some |more |another |to be )?(\w+(?: name| label| title| look| home)?)", re.I)
_DONE_TO = frozenset("done built made created added updated finished live ready set sent it that this them these those both all".split())


def _tokens(text: str) -> list[tuple[str, int]]:
    return [(m[0].casefold(), m.start()) for m in re.finditer(rf"{_NAME}+|[^\W_{_NAME}]+(?:['_][^\W_{_NAME}]+)*", text)]


def _own_act(word: str, listed: "Listed") -> bool:
    """Whether the question itself proposes this act, or the list's own reading (_request) judges it."""
    acts = {c for i in listed.items if i.listed for c in i.acts}
    return word in listed.own or bool(CLASSES.get(word, set()) & acts)


def _short(word: str) -> bool:
    """"I'm", "that's", "we've": a subject and its verb in one word."""
    return word.partition("'")[0] in ("i", "we", "you", "they", "he", "she", "it", "that", "this", "there", "here", "who", "let", "what") and "'" in word


def _an_object(tokens: list, k: int, listed: "Listed") -> bool:
    """Whether what stands here is a thing of the question: a name, "it", "the ...", or a word of its own. A small word may come first ("hold back Size")."""
    if k < len(tokens) and tokens[k][0] in _SMALL:
        k += 1
    if k >= len(tokens):
        return False
    word = tokens[k][0]
    return word[0] == _NAME or word in _OBJECT or word in KINDS or stem(word) in listed.words and word not in NEUTRAL | HOW | refusals.HARMLESS


def _did_too(answer: Answer, at: int, word: str) -> bool:
    """Whether a clause that opens on this word goes on telling what somebody did: "the board met and approved it"."""
    return word.endswith("ed") and bool(re.search(r"\b(?:i|we|they|he|she|board|director|team|everyone|everybody) (?:all |both |just )?(?:\w+ed|met|saw|read|went|sat|had)\b[^.;!?]*\band\s*$", answer.words[:at], re.I))


def acts_on(answer: Answer, listed: "Listed", at: int, end: int, strict: bool) -> bool:
    """Whether this clause has a word nobody listed that acts on something of the question: "nix Size", "you can jettison it", "I'd like the set nuked". What
    an unlisted word is, is never guessed from the word: it is one that asks when it stands where a request has its verb and takes an object. Everywhere else
    ("right after Plot size", "our board adores it") it says how something is. strict, for access and production: with no object too."""
    text = answer.seen[at:end]
    tokens = _tokens(text)
    known = lambda w: w in refusals.HARMLESS or w in refusals.CHEER or w in HOW or w in LOOSE - {"change", "changes", "edit", "edits", "update", "updates", "work"} or w in NEUTRAL or w in NUMBERS or w.isdigit()  # noqa: E731
    judged = lambda w: w in CLASSES or w in ASKS_FOR or w in OTHER or _own_act(w, listed) or w[0] == _NAME or w in _OBJECT or w in KINDS or w in SPOT or w in STATES or w in SPOTS  # noqa: E731  _request reads these
    k = 0
    while k < len(tokens) and (tokens[k][0] in _LEADS or tokens[k][0] in HOW) and tokens[k][0] not in ("the",):
        k += 1
    spots = {k} | {n + 1 for n, (w, _) in enumerate(tokens) if w in _ASKS_TO}
    for n in sorted(x for x in spots if x < len(tokens)):
        word = tokens[n][0]
        if known(word) or judged(word) or word.endswith("ly") or _short(word):
            continue
        before = tokens[n - 1][0] if n else ""
        if before in ("i", "we", "they", "he", "she", "you", "and", "or", "but") and re.search(r"(?:ed|[^s]s)$", word):
            continue  # it says what somebody did: "I printed it"
        if n == k and _did_too(answer, at, word):
            continue
        if before in ("i", "we") and n == k:
            continue
        if _an_object(tokens, n + 1, listed) and not (before == "to" and n > 1 and tokens[n - 2][0] in ("thanks", "thank", "happy", "glad", "excited", "great", "good", "nice", "lovely", "ready", "wait", "pleased")):
            return True
    m = _WANTS.search(answer.covered[len(answer.seen[:at].rstrip()):end])
    done = _HAVE_IT.search(answer.covered[len(answer.seen[:at].rstrip()):end])
    if done and refusals.VERBS.get(done[1].casefold(), ("",))[0] == "past" and not _own_act(done[1].casefold(), listed):
        return True  # "I want the form lost", "get her access limited"
    if m and m[1].casefold() not in _DONE_TO and not known(m[1].casefold()) and not _own_act(m[1].casefold(), listed):
        return True
    m = _NEEDS_DOING.search(text)
    make = re.search(rf"\bmake (?:{_NAME}+|it|that|this|them|these|those|both|all of (?:it|them)|the \w+) (\w+)", text, re.I)
    if make and not known(make[1].casefold()) and make[1].casefold() not in _DONE_TO | {"happen", "so", "work", "public", "please"} | set(STATES) and not {"update"} & listed.own:
        return True
    if make and make[1].casefold().endswith("er") and stem(make[1].casefold()) not in listed.words:
        return True  # "make it friendlier"
    if m and re.search(r"\b(?:better|new|different|another|other|clearer|shorter|longer) \w+|\b(?:work|rethink|redo|revision|overhaul|tweak|change|fix|review|cleanup|refresh)\w*$", m[0], re.I):
        return True
    return bool(m and not known(m[1].casefold()) and not _own_act(m[1].casefold(), listed) and (m[1].casefold().endswith("ing") or m[0].startswith(_NAME) and strict))


_STATES_IT = frozenset("""i we it this that they he she everyone everybody you i'm we're it's that's this's they're she's he's you're i've we've you've they've the our my your their these those all both looks look sounds sound reads read works
    work feels seems makes love loving like happy glad""".split())


def narrows(answer: Answer, listed: "Listed", at: int, end: int, strict: bool) -> bool:
    """Whether what follows the yes, or the act it says back, narrows it with words the question does not have: "with minor changes", "build it in dark mode", "under
    protest". A clause that states something ("our director went through it with the board") narrows nothing. strict, for access and production: another
    person's name, or a statement about who gets it, with a word that is not known to be harmless, is a doubt too."""
    text = refusals.HARMLESS_ENDS.sub(lambda m: " " * len(m[0]), answer.seen[at:end])
    tokens = _tokens(text)
    fine = lambda w: (_short(w) or w[0] == _NAME or w in HOW or w in NEUTRAL or w in refusals.HARMLESS or w in refusals.CHEER or w in LOOSE or w in KINDS or w in NUMBERS or w.isdigit() or stem(w) in listed.words or w in CLASSES or w in ASKS_FOR or w in listed.own  # noqa: E731
                      or w in SPOT or w in SPOTS or w in STATES or stem(w) in listed.stems)
    k = 0
    while k < len(tokens) and tokens[k][0] in {"yes", "yep", "yeah", "yup", "ok", "okay", "sure", "and", "so", "please", "approved", "agreed", "confirmed", "just", "go", "ahead", "do", "then", "proceed", "continue", "man", "definitely", "absolutely"}:
        k += 1
    if k >= len(tokens) or re.match(GOES_ON, text.strip(), re.I) or _did_too(answer, at, tokens[k][0]) and all(w == "it" or w in refusals.HARMLESS or w in NEUTRAL or w in HOW for w, _ in tokens[k + 1:]):
        return False
    first = tokens[k][0]
    acting = first in listed.own or first in ("do", "it") and k and tokens[k - 1][0] == "do" or first in refusals.NARROWS or first[0] == _NAME and k + 1 < len(tokens) and tokens[k + 1][0] in refusals.NARROWS
    if strict:
        for w, n in tokens[k:] if listed.who or {"give", "grant", "assign"} & listed.own else ():
            if answer.words[at + n:at + n + 1].isupper() and not fine(w) and len(w) > 1 and re.search(r"[a-z]", answer.words) and not (answer.words[:at + n].rstrip()[-1:] in ("", ".", "!", "?") and len(tokens) == 1):
                return True
        if re.search(rf"\b(?:from|off) (?:{_NAME}|her\b|him\b)", text, re.I) or listed.who and re.search(r"\b(?:from|off) (\w+)", text, re.I) and re.search(r"\b(?:from|off) (\w+)", text, re.I)[1].casefold() in listed.who:
            return True
        if first in ("she", "he", "she's", "he's", "her", "his") or first in listed.who or first[0] == _NAME:
            return any(not fine(w) for w, _ in tokens[k:])
    plain_word = lambda w: _short(w) or w[0] == _NAME or w in HOW or w in NEUTRAL or w in refusals.HARMLESS or w in refusals.CHEER or w in LOOSE or w in NUMBERS or w.isdigit()  # noqa: E731
    if not listed.who and answer.words[at + tokens[k][1]].isupper() and k + 1 == len(tokens) and re.match(r"\s+and (?:i|we|my \w+) ", answer.words[end:], re.I):
        return False  # "Fern and I both looked at it"
    if not listed.who and answer.words[at + tokens[k][1]].isupper() and k + 1 < len(tokens) and tokens[k + 1][0] in ("is", "are", "and", "agrees", "agreed", "likes", "loves", "loved", "liked", "approves", "approved", "looked", "read", "saw", "knows"):
        return False  # "Fern agrees"
    if not acting:
        # a few words with no verb of the question and nothing of its list: praise, or something nobody can place ("loosely", "budget permitting", "any downside")
        lists = any(w[0] == _NAME or w in listed.stems or stem(w) in listed.stems for w, _ in tokens[k:])
        return first not in _STATES_IT and not _short(first) and not lists and not (set(w for w, _ in tokens[k:]) & (set(CLASSES) - {"right", "like", "so"})) and any(not plain_word(w) for w, _ in tokens[k:])
    if any(w.endswith("ly") and not fine(w) and (tokens[n + 1][0] if n + 1 < len(tokens) else "") not in ("after", "before", "to", "at", "into", "under", "beside", "below", "above") for n, (w, _) in enumerate(tokens) if n > k):
        return True  # "build it locally"
    fine = lambda w: plain_word(w) and (w not in refusals.CHEER or w in HOW or w in refusals.HARMLESS or w in NEUTRAL) or w in KINDS or stem(w) in listed.words or w in listed.own or w in STATES or w in SPOTS or w in SPOT or stem(w) in listed.stems  # noqa: E731
    for n, (w, _) in enumerate(tokens[k:], k):
        if w == "for" and not {"give", "assign", "grant"} & listed.own and n + 1 < len(tokens) and (tokens[n + 1][0][0] == _NAME or answer.words[at + tokens[n + 1][1]].isupper() and re.search(r"[a-z]", answer.words)):
            return True  # "build it for Contact records"
        if w in refusals.NARROWS and n + 1 < len(tokens):
            after = list(itertools.takewhile(lambda x: x not in ("for", "and", "so", "because"), [x for x, _ in tokens[n + 1:n + 6]]))
            after = [x for x in after if not x.endswith("ly")]  # "with the years question snugly after Plot size": the ones that count were looked at above
            if not after:
                continue
            if any(not fine(x) for x in after) and not (w in ("with", "by", "to", "on", "in") and after[0] in ("our", "my", "the") and not strict and n > k + 2):
                return True
    return False


def puts_it_off(answer: Answer, listed: "Listed") -> list:
    """[(where, the words, what they are)] for every time and date in an answer (refusals.WHEN). A yes is for now, so any of them is a deferral. Not one: a time the question
    says itself, beside something of it ("add the choice Early spring"); a courtesy ("talk soon"); and what was, or how long it took. "From now", "in a week" and
    their like are still to come whatever stands beside them."""
    cover = lambda m: " " * len(m[0])  # noqa: E731
    text = re.sub(r"\btake it from here\b", cover, refusals.COURTESY.sub(cover, answer.covered), flags=re.I)
    for m in re.finditer(rf"\b(?:over|during|until|till|by|in|on|next|this|come|before) (?:the )?({_NAME}+)", text):  # "over the summer", where Summer is a choice too
        if refusals.WHEN.fullmatch("in " + answer.words[m.start(1):m.end(1)]):
            text = text[:m.start(1)] + answer.words[m.start(1):m.end(1)] + text[m.end(1):]
    past = refusals.NOT_AHEAD.sub(cover, text)
    question, out = f" {said(answer.typed_question)} ", []
    spans = [(m.start(), m[0]) for m in refusals.WHEN.finditer(past)] + [(m.start(), m[0]) for m in refusals.STILL_AHEAD.finditer(text)]
    for at, words in sorted(set(spans)):
        start = max((m.end() for m in re.finditer(r"[.,;!?\n](?=\s)", text[:at])), default=0)
        end = at + len(words) + re.search(r"[.,;!?\n](?=\s|$)|$", text[at + len(words):]).start()
        beside = {stem(w) for w in said(text[start:at] + " " + text[at + len(words):end]).split()} - {stem(w) for w in NEUTRAL | HOW | LOOSE}
        its_own = f" {said(words)} " in question and (_NAME in text[start:end] or beside & {stem(w) for w in question.split()})
        if not its_own:
            out.append((at, answer.words[at:end].strip(" .!,;\"\u201c\u201d\n") or words, "a later time"))
    return out


def of_a_class(answer: Answer, listed: "Listed") -> list:
    """[(where, the words, what they are)] for the words of refusals.py in an answer. What the question says itself is no evidence: its own act, and its own words."""
    out, question = [], said(answer.question)
    tokens = _tokens(answer.open)
    for n, (word, at) in enumerate(tokens):
        kind, what = refusals.VERBS.get(word, ("", ""))
        if not kind and word in refusals.NOT_YET and not _own_act(word, listed):  # "check it with Fern": asked of the chat, or put before the yes
            before, after = tokens[n - 1][0] if n else "", tokens[n + 1][0] if n + 1 < len(tokens) else ""
            start = not n or bool(re.search(r"[.,;:!\n]", answer.seen[tokens[n - 1][1] + len(before):at])) or before in _ASKS_TO - {"by", "you", "i", "and"} | {"yes", "and", "first", "ahead"}
            if refusals.NOT_YET[word] == "base" and start and before not in ("i", "we") and not (word in AFFIRM_VERBS and after not in ("with", "by", "to", "the")):
                out.append((at, answer.upto(at), "a condition"))
            continue
        if not kind or _own_act(word, listed) or word.startswith("switch") and n + 1 < len(tokens) and tokens[n + 1][0] in ("on", "off"):
            continue
        before = tokens[n - 1][0] if n else ""
        if kind == "s" and what == "a change" or kind == "past" and what == "a change" and before in _SUBJECT:
            continue  # "it replaces our paper form", "we dropped the paper one": what was, and nothing asked
        if word in refusals.ALSO_NOUNS and before not in ("yes", "ok", "okay", "to", "please", "and", "then", "just", "let's", "can", "could", "should", "would", "ahead", "it", "that", "them", "this", "be") and before[:1] != _NAME and n \
                and not re.search(r"[.,;:!\n]", answer.seen[tokens[n - 1][1] + len(before):at]):
            continue
        if f"{word} {tokens[n + 1][0]}" in question if n + 1 < len(tokens) and tokens[n + 1][0][0] != _NAME else False:
            continue
        out.append((at, answer.upto(at), what))
    for what, pattern in refusals.PHRASES:
        for m in pattern.finditer(answer.open.replace(_NAME, refusals.NAMED)):
            if what != "a question" and m[0].strip() and said(m[0]) and refusals.NAMED not in m[0] and re.search(rf"\b{re.escape(said(m[0]))}\b", question) and len(said(m[0]).split()) > 1:
                continue
            if re.match(r"(?:keep|keeping|leave|leaving)\b", m[0], re.I) and m[0].casefold().endswith(" off") and refusals.NAMED not in m[0] and not re.search(r"\b(?:it|them|that|this|her|him)\b", m[0], re.I) \
                    and not restates.stems(m[0]) & {w for i in listed.items for w in i.words("head")}:
                continue  # "keep sending switched off": it says what stays as it is, of nothing on the list
            out.append((m.start(), answer.upto(m.start()) or m[0], what))
    if not {"rename", "change"} & {c for i in listed.listed for c in i.acts}:
        for m in re.finditer(r"\b(?:change|edit|update|fix|correct|improve) (?:the|its|their|a|that|this) (?:\w+ )?(?:names?|labels?|titles?|words|wording|text|subject|order|colou?rs?|description|size|type|length)\b", answer.seen, re.I):
            out.append((m.start(), answer.upto(m.start()), "a change"))
    for m in refusals.STILL_TO_COME.finditer(answer.seen):
        out.append((m.start(), answer.upto(m.start()) or m[0], "an approval that is still to come"))  # partner-clean: allow R4
    return out


# ---------------------------------------------------------------- what is true of the question, in words it does not use
_NOT_LIVE, _LIVE = r"test|testing|sandbox|scratch|dev|development", r"production|prod|live"
OF_ORG = re.compile(rf",? \b(?:in|into|on) (?:(?:the|my|our|this|that) (?:({_NOT_LIVE})|({_LIVE}))|()(?-i:(?:production|prod)))(?: (?:org|sandbox|environment))?(?= *(?:$|[.,;:!?]|\b(?:and|with|now|please|thanks|as|then)\b))", re.I)
_X = r"((?:[\w'\"\u201c\u201d-]+ ){0,4}?[\w'\"\u201c\u201d-]+)"
LEFT_FOR_LATER = re.compile("|".join((
    rf",? ?\b(?:(?:and|with|but) )?(?:the )?{_X} (?:is |are |being |to be )?(?:left|saved|parked|kept|set aside|waiting|coming) (?:for |until |till )?later(?: on)?\b",
    rf",? ?\b(?:(?:and|with|but|we can|we'll|let's|i'll|just) )*(?:leave|leaving|save|saving|keep|keeping|park|parking|do|doing) (?:the )?{_X} (?:for |until |till )?later(?: on)?\b",
    rf",? ?\b(?:(?:and|with|but) )?(?:the )?{_X} (?:can|will) (?:wait|come|follow)(?: (?:for |until |till )?later(?: on)?)?(?= *(?:$|[.,;:!?]|please\b|thanks\b|for now\b))")), re.I)
_NOT_NOW = re.compile(r"\b(?:not required yet|not in this build|leaves? .{1,40}\boff|left for later|later|not yet|waits?|the next step after|not built)\b", re.I)
_ALREADY = re.compile(r"\b(?:i|we|they|he|she|everyone|everybody|(?:the|my|our) \w+)\b[^.;!?\n]*?\b(?:\w{2,}ed|went|had|saw|read|met|spoke|did|ran|sat|got|was|were|took|gave|sent)\b[^.;!?\n]*?"
                      rf"(\b(?:earlier )?this (?:morning|afternoon|evening|week)\b|\b(?:late )?last (?:night|week|month|year|{DAYS})\b|\byesterday\b|\bover (?:lunch|coffee|dinner|breakfast)\b|\bon (?:{DAYS})\b|\b(?:at|over) the weekend\b)", re.I)


def _left_out(state: dict, thing: str) -> bool:
    """Whether what is left for later is no part of this build: the question says so of it, or neither the question nor the design has it."""
    words = {stem(w) for w in said(thing).split() if w not in NEUTRAL | HOW and w not in NOUNS}
    if not words or re.search(rf"\b(?:{A_NO})\b", thing, re.I) or {"it", "them", "this", "that", "all", "everything", "rest", "one", "ones"} & set(said(thing).split()):
        return False
    question = str((state.get("question") or {}).get("text") or "")
    about = [x for x in re.split(r"(?<=[.?!;]) |\n", question) if words <= {stem(w) for w in said(x).split()}]
    if about:
        return all(_NOT_NOW.search(x) for x in about)
    held = " ".join(str(v) for v in _values([state.get("as_planned"), [r.get("body") for r in state.get("requests") or [] if r.get("kind") != "read"]]))
    return not words & {stem(w) for w in said(held).split()}


def _values(node):
    """Each text of the design, and the name of each setting that is on."""
    if isinstance(node, dict):
        for k, v in node.items():
            if v not in (None, False, "", [], {}):
                yield str(k).replace("_", " ")
                yield from _values(v)
    elif isinstance(node, list):
        for x in node:
            yield from _values(x)
    elif isinstance(node, str):
        yield node


def agreed(state: dict, words: str) -> str:
    """The answer less what is true of this question as it is: "in the test org" of a sandbox, "with payment left for later" of a build that has none, and when they
    looked at it ("we went through it this morning"). Anything of the kind that is not true stays, and is read as what it is."""
    text = words.replace("\u2019", "'")
    org = str(state.get("org") or "")
    true = 1 if "(a sandbox or scratch org)" in org else 2 if "(production)" in org else 0
    if true and not any(m[3 - true] or true == 1 and m[3] is not None for m in OF_ORG.finditer(text)) and not re.search(rf"\b(?:{_LIVE if true == 1 else _NOT_LIVE})\b", text, re.I):
        text = OF_ORG.sub("", text)
    text = LEFT_FOR_LATER.sub(lambda m: "" if _left_out(state, next(x for x in m.groups() if x)) else m[0], text)
    return _ALREADY.sub(lambda m: m[0][:m.start(1) - m.start()].rstrip(), text) if _ALREADY.search(text) else words if text == words.replace("\u2019", "'") else text


FIRM = re.compile(r"\b(?:yes+|affirmative|yep|yeah|yup|yea|absolutely|definitely|certainly|of course|go ahead|go for it|(?<!i )(?<!we )(?<!they )(?<!you )do it|please do(?! not)|proceed|by all means|^go on then|(?<=i )approve|(?<=we )approve|^approve|approved|(?<=i )confirm|"
                  r"(?<=we )confirm|^confirm(?=ed\b|$| it| this| all)(?:ed)?|confirmed|agreed|(?<=i )agree|(?<=we )agree|let's (?:do it|go))\b")
WEAK = re.compile(r"\b(?:ok|okay|(?<!make )(?<!making )(?<!not )(?<!be )sure)\b")
A_DOUBT = re.compile(r"\b(?:(?:i|we)(?:'d| would| do| just)* (?:think|guess|suppose)|probably|maybe|perhaps|possibly|unsure|not (?:\w+ )?(?:sure|certain))\b", re.I)
_LINE = re.compile(r"^[ \t]*(?:>|&gt;)+[ \t]*(.*)$", re.M)  # a line quoted from another message
_SPAN = re.compile(r"[\"\u201c\u201d]([^\"\u201c\u201d]*)[\"\u201c\u201d]|(?<![\w'])'([^'\n]*)'(?!\w)|`([^`]*)`|\u00ab([^\u00bb]*)\u00bb")


def _of_the_question(state: dict, text: str) -> bool:
    return bool(said(text)) and f" {said(text)} " in f" {said((state.get('question') or {}).get('text'))} "


def own_words(state: dict, words: str) -> tuple[str, tuple | None]:
    """(what the person wrote themselves, what of it is somebody else's words and stands against a yes). The question quoted back is nothing they say; a yes in quotes is not
    theirs, and any other line quoted from another message may be a change, so it is asked about (issue 748)."""
    text = words.replace("\u2019", "'").replace("\u2018", "'")
    if not _LINE.search(text) and not _SPAN.search(text):
        return words, None
    for line in _LINE.finditer(text):
        if line[1].strip() and not _of_the_question(state, line[1]):
            return words, (line[0].strip(), "somebody else's words")
    text = _LINE.sub(" ", text)
    text = _SPAN.sub(lambda m: " " if re.match(r"\W*shall i\b.*\?\W*$", m[0], re.I | re.S) and _of_the_question(state, m[0]) else m[0], text)
    held = [m[0] for m in _SPAN.finditer(text) if holds_a_yes(m[0])]
    return text, (held[0], "somebody else's words") if held else None


def holds_a_yes(quoted: str) -> bool:
    return bool(FIRM.search(quoted.casefold()) or WEAK.search(quoted.casefold()))


def without_quoted_yes(words: str) -> str:
    return _SPAN.sub(lambda m: " " if holds_a_yes(m[0]) else m[0], words)


def doubt(state: dict, words: str) -> tuple | None:
    """The first doubt anywhere in the person's own words, whatever it is about: "Yes. I think the names are right." is asked again. A choice of the form called "Not sure", typed as it is
    there, is its name."""
    text = _SPAN.sub(lambda m: " " * len(m[0]), words.replace("\u2019", "'"))
    plan = json.dumps(state.get("as_planned") or {}, ensure_ascii=False)
    for m in A_DOUBT.finditer(text):
        if not (m[0][0].isupper() and m[0][:2].casefold() not in ("i ", "i'", "we") and text[:m.start()].rstrip()[-1:] not in ("", ".", "!", "?", ",", ";") and f'"{m[0]}"' in plan):
            return re.split(r"[.!?\n]", text[m.start():])[0].strip(" ,;"), "a doubt"
    return None


AFFIRM_VERBS = frozenset(("approve", "confirm"))
GIVES = re.compile(rf"\b(?:you(?:'ve| have)?(?: got)?(?! (?:want|need|would|could|expect|ask|like|hope|require|seek|await))|here's|here is|(?:i|we)(?:'m| am|'re| are)? (?:hereby )?(?:give|giving)(?: you)?|consider (?:this|it)|take (?:this|it) as|this is|that's|that is|it's|it is) (?:\w+ )?(?:my|our|the|a|an) (?:\w+ )?{refusals._AN_OK}\b", re.I)
_CLAUSE = re.compile(r"(?:[,:(]|\s[-\u2013\u2014]+)\s*|\s+(?=(?:and|so|then) )")


def affirmed(state: dict, words: str) -> bool:
    """Whether the answer holds its writer's own yes: said at the start of the message or of a clause of its own. A yes that somebody else gave, that is waited for,
    needed, asked for, hoped for or imagined is none (refusals.NOT_MINE), nor is one in quotes or in a question. "OK" and "sure" start any sentence, so they count
    where nothing else is said. A question that says so (`yes_to`'s "only_yes") takes the word itself and no "go ahead"."""
    text = words.replace("\u2019", "'").replace("\u2018", "'").casefold()
    org = (state.get("namespace_check") or {}).get("name")
    text = text.replace(str(org).casefold(), " ") if org else text  # "Yes Foundation" says no yes
    whole = re.fullmatch(r"\s*[\"\u201c]([^\"\u201d]*)[\"\u201d]\s*", text)
    text = whole[1] if whole else re.sub(r"[\"\u201c][^\"\u201d]*[\"\u201d]", " something ", text)
    only = (state.get("yes_to") or {}).get("only_yes")
    text = MAY_YOU.sub(lambda m: f" {m[1]} ", text)
    text = re.sub(r"</?\w+>|\bdon't worry\b|\b(?:no|not a) (?:problem|problems|worries|changes|questions|objections)(?: at all| from (?:me|us))?\b|\b(?:i )?can't wait\b", " , ", text)
    loose = False
    for sentence in re.findall(r"(?:[^.!;\n?]|\?(?=[\"\u201d]?,? [a-z]))+\??", text):
        if sentence.endswith("?"):
            continue
        governed = False
        for clause in (x.strip() for x in _CLAUSE.split(sentence) if x and x.strip()):
            governed = governed and not refusals.SO.match(clause)
            for m in (A_YES if only else FIRM).finditer(clause):
                if not governed and _is_own(clause, m.start(), m.end()):
                    return True
            if not only and not governed:
                m = GIVES.search(clause)
                if m and not re.search(r"\b(?:not|never|no|n't|if|would)\b", clause[:m.end()]) and not refusals.NOT_GIVEN.match(clause[m.end():]) and set(clause[:m.start()].split()) <= refusals.BEFORE_IT:
                    return True
                m = WEAK.search(clause)
                loose = loose or bool(m and _is_own(clause, m.start(), m.end()))
            governed = governed or bool(refusals.NOT_MINE.search(clause)) and not refusals.SO.search(clause)
    if not loose:
        return False
    asked = {stem(w) for w in said((state.get("question") or {}).get("text")).split()}
    if refusals.NOTED.search(text):
        return False
    return all(w in HOW | LOOSE | NEUTRAL | refusals.BEFORE_IT or stem(w) in asked for w in said(POLITE.sub(" ", text)).split())


def _is_own(clause: str, at: int, end: int) -> bool:
    said_so = re.sub(r"\b(?:i|we|us|i'm|we're)(?: all| both)? (?:say|saying) $", " ", re.sub(r"\b(?:both|all) of us\b", "we", clause[:at]))  # "I say yes"
    lead = [w for w in re.findall(r"[\w']+", said_so)]
    if re.search(r"\byou (?:\w+ )?(?:want|need|like|love|expect|hope|ask)\b", said_so):
        return False  # "you want a yes from me"
    if re.match(r"agreed|approved?|confirm(?:ed)?", clause[at:]) and re.match(r"\s*with (?!all\b|pleasure|everything|thanks|that\b|it\b|this\b|these\b|those\b|the (?:list|plan|above)|both\b|you\b)", clause[end:]):
        return False  # "confirmed with Fern"
    return set(lead) <= refusals.BEFORE_IT and not (lead and refusals.STARTS_A_QUESTION.match(clause)) and not refusals.NOT_GIVEN.match(clause[end:]) \
        and not (lead and lead[-1] == "please" and re.match(r"approve|confirm", clause[at:])) and not (lead and lead[-1] in ("to", "for") and not set(lead) & {"happy", "glad", "ready", "good", "free", "you", "pleased", "delighted", "thrilled", "excited", "say"})
