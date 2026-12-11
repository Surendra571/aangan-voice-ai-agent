"""Deterministic bilingual (English/Hindi) utterance parser and field extractor."""

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from enum import StrEnum

from app.core.enums import IncomeMode, Occupation, Ownership, PropertyType


class FieldConfidence(StrEnum):
    """Certainty level of an extracted field value."""

    CONFIRMED = "CONFIRMED"
    UNCLEAR = "UNCLEAR"
    MISSING = "MISSING"


@dataclass(frozen=True)
class ExtractedField:
    """Single extracted field value with confidence."""

    value: object
    confidence: FieldConfidence


@dataclass(frozen=True)
class ExtractionResult:
    """Structured extraction output from a single customer utterance."""

    fields: dict[str, ExtractedField] = field(default_factory=dict)
    loan_transfer_detected: bool = False
    busy_detected: bool = False
    wrong_customer_detected: bool = False
    repeat_requested: bool = False
    refusal_detected: bool = False
    callback_time_hint: str | None = None
    yes_no_answer: bool | None = None
    is_uncertain_utterance: bool = False


_UNCERTAINTY_PATTERNS = (
    r"\bnot\s+sure\b",
    r"\bunsure\b",
    r"\bmaybe\b",
    r"\bprobably\b",
    r"\bi\s+think\b",
    r"\bdon'?t\s+know\b",
    r"\bapprox(?:imately)?\b",
    r"\baround\b",
    r"\broughly\b",
    r"\bshayad\b",
    r"\bpata\s+nahi\b",
    r"\blagbhag\b",
    r"\bconfirm\s+nahi\b",
    r"\[inaudible\]",
    r"\[noise\]",
    r"\.\.\.$",
)

_LOAN_TRANSFER_PATTERNS = (
    r"\bexisting\s+(?:property\s+)?loan\b",
    r"\balready\s+have\s+a\s+loan\b",
    r"\bongoing\s+loan\b",
    r"\bbalance\s+transfer\b",
    r"\btransfer\s+(?:my\s+)?loan\b",
    r"\breduce\s+(?:my\s+)?emi\b",
    r"\blower\s+(?:my\s+)?emi\b",
    r"\bemi\s+kam\b",
    r"\bkam\s+emi\b",
    r"\bpehle\s+se\s+loan\b",
    r"\bloan\s+chal\s+raha\b",
    r"\bloan\s+transfer\b",
    r"पहले\s+से\s+लोन",
    r"ईएमआई\s+कम",
)

_BUSY_PATTERNS = (
    r"\bbusy\b",
    r"\bcall\s+(?:me\s+)?later\b",
    r"\bcall\s+back\b",
    r"\bnot\s+a\s+good\s+time\b",
    r"\bin\s+a\s+meeting\b",
    r"\bdriving\b",
    r"\bvyast\b",
    r"\bbaad\s+mein?\s+call\b",
    r"\babhi\s+time\s+nahi\b",
    r"व्यस्त",
    r"बाद\s+में\s+कॉल",
)

_WRONG_CUSTOMER_PATTERNS = (
    r"\bwrong\s+number\b",
    r"\bwrong\s+person\b",
    r"\bnot\s+(?:speaking|here)\b",
    r"\bi\s+am\s+not\s+[a-z]+\b",
    r"\bgalat\s+number\b",
    r"\bkoi\s+aur\b",
    r"गलत\s+नंबर",
)

_REPEAT_PATTERNS = (
    r"\brepeat\b",
    r"\bsay\s+that\s+again\b",
    r"\bpardon\b",
    r"\bcome\s+again\b",
    r"\bdobara\s+(?:boliye|bataiye|kahiye)\b",
    r"\bsamajh\s+nahi\s+aaya\b",
    r"दोबारा\s+बोलिए",
)

_REFUSAL_PATTERNS = (
    r"\bwon'?t\s+(?:tell|share|answer)\b",
    r"\brefuse\s+to\b",
    r"\bnone\s+of\s+your\s+business\b",
    r"\bnahi\s+batana\b",
    r"\bnot\s+comfortable\s+sharing\b",
)

_YES_PATTERNS = (
    r"\byes\b",
    r"\byeah\b",
    r"\byep\b",
    r"\bsure\b",
    r"\bokay\b",
    r"\bok\b",
    r"\bagree\b",
    r"\bproceed\b",
    r"\bhaan\b",
    r"\bha\b",
    r"\bji\b",
    r"\btheek\s+hai\b",
    r"\bchalega\b",
    r"हाँ",
    r"जी",
)

_NO_PATTERNS = (
    r"\bno\b",
    r"\bnope\b",
    r"\bnahi\b",
    r"\bna\b",
    r"\bdecline\b",
    r"\bnot\s+interested\b",
    r"\bdon'?t\s+want\b",
    r"\bcancel\b",
    r"नहीं",
)

_WORD_NUMBERS: dict[str, int] = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "twelve": 12,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "seventy-five": 75,
    "seventy five": 75,
    "eighty": 80,
    "ninety": 90,
    "ek": 1,
    "do": 2,
    "teen": 3,
    "paanch": 5,
    "das": 10,
    "pandrah": 15,
    "bees": 20,
    "pachas": 50,
    "pachattar": 75,
}


class FieldExtractor:
    """Extracts structured LAP eligibility fields and intents from text utterances."""

    def extract(
        self,
        utterance: str,
        *,
        current_question: str | None = None,
    ) -> ExtractionResult:
        """Parse an English, Hindi, or Hinglish utterance into structured fields."""
        text = utterance.strip()
        lower = text.lower()
        if not lower:
            return ExtractionResult()

        is_uncertain = self._matches_any(lower, _UNCERTAINTY_PATTERNS)
        confidence = (
            FieldConfidence.UNCLEAR if is_uncertain else FieldConfidence.CONFIRMED
        )

        loan_transfer = self._matches_any(lower, _LOAN_TRANSFER_PATTERNS)
        busy_detected = self._matches_any(lower, _BUSY_PATTERNS)
        wrong_customer = self._matches_any(lower, _WRONG_CUSTOMER_PATTERNS)
        repeat_requested = self._matches_any(lower, _REPEAT_PATTERNS)
        refusal_detected = self._matches_any(lower, _REFUSAL_PATTERNS)
        callback_hint = self._extract_callback_hint(text) if busy_detected else None
        yes_no = self._extract_yes_no(lower)

        fields: dict[str, ExtractedField] = {}

        if not repeat_requested and not refusal_detected and not wrong_customer:
            prop = self._extract_property_type(lower)
            if prop is not None:
                fields["property_type"] = ExtractedField(
                    value=prop, confidence=confidence
                )

            ownership = self._extract_ownership(lower)
            if ownership is not None:
                fields["ownership_status"] = ExtractedField(
                    value=ownership, confidence=confidence
                )

            docs = self._extract_documents(
                lower, current_question=current_question, yes_no=yes_no
            )
            if docs is not None:
                fields["original_documents_available"] = ExtractedField(
                    value=docs, confidence=confidence
                )

            occupation = self._extract_occupation(lower)
            if occupation is not None:
                fields["occupation"] = ExtractedField(
                    value=occupation, confidence=confidence
                )

            income_mode = self._extract_income_mode(lower)
            if income_mode is not None:
                fields["income_mode"] = ExtractedField(
                    value=income_mode, confidence=confidence
                )

            tenure = self._extract_tenure(lower)
            if tenure is not None:
                fields["requested_tenure_years"] = ExtractedField(
                    value=tenure, confidence=confidence
                )

            amounts = self._extract_amounts(lower, current_question=current_question)
            for field_name, amount_val in amounts.items():
                fields[field_name] = ExtractedField(
                    value=amount_val, confidence=confidence
                )

        return ExtractionResult(
            fields=fields,
            loan_transfer_detected=loan_transfer,
            busy_detected=busy_detected,
            wrong_customer_detected=wrong_customer,
            repeat_requested=repeat_requested,
            refusal_detected=refusal_detected,
            callback_time_hint=callback_hint,
            yes_no_answer=yes_no,
            is_uncertain_utterance=is_uncertain,
        )

    @staticmethod
    def _matches_any(text: str, patterns: tuple[str, ...]) -> bool:
        return any(re.search(pattern, text) for pattern in patterns)

    @staticmethod
    def _extract_yes_no(lower: str) -> bool | None:
        has_yes = FieldExtractor._matches_any(lower, _YES_PATTERNS)
        has_no = FieldExtractor._matches_any(lower, _NO_PATTERNS)
        if has_yes and not has_no:
            return True
        if has_no and not has_yes:
            return False
        return None

    @staticmethod
    def _extract_callback_hint(text: str) -> str | None:
        match = re.search(
            r"(?:at|around|after|tomorrow|evening|morning|afternoon|baje|kal|shaam)\s+[^,.!?]+",
            text,
            re.IGNORECASE,
        )
        return match.group(0).strip() if match else None

    @staticmethod
    def _extract_property_type(lower: str) -> PropertyType | None:
        candidates: list[tuple[int, PropertyType]] = []
        mapping: tuple[tuple[str, PropertyType], ...] = (
            (
                r"(?:\b(agricultural|agrikalchar|agri|farm(?:land)?|kheti)\b|कृषि|खेती)",
                PropertyType.AGRICULTURAL,
            ),
            (
                r"(?:\b(industrial|indastrial|factory|warehouse|godown)\b|इंडस्ट्रियल|फैक्ट्री)",
                PropertyType.INDUSTRIAL,
            ),
            (
                r"(?:\b(commercial|komarshal|shop|office|dukaan|dukan|showroom)\b|कमर्शियल|दुकान)",
                PropertyType.COMMERCIAL,
            ),
            (
                r"(?:\b(residential|residenshal|home|house|flat|apartment|ghar|makaan)\b|रेजिडेंशियल|घर|मकान)",
                PropertyType.RESIDENTIAL,
            ),
        )
        for pattern, ptype in mapping:
            for m in re.finditer(pattern, lower):
                prefix = lower[max(0, m.start() - 12) : m.start()]
                if re.search(r"\b(not|no|nahi)\s+$", prefix):
                    continue
                candidates.append((m.start(), ptype))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0])
        return candidates[-1][1]

    @staticmethod
    def _extract_ownership(lower: str) -> Ownership | None:
        candidates: list[tuple[int, Ownership]] = []
        for pattern, val in (
            (
                r"(?:\b(sole|single|only\s+me|apne\s+naam|akele)\b|सिंगल|अकेले)",
                Ownership.SOLE,
            ),
            (
                r"(?:\b(joint|co-?owner|sanyukt|milkar)\b|जॉइंट|संयुक्त)",
                Ownership.JOINT,
            ),
        ):
            for m in re.finditer(pattern, lower):
                prefix = lower[max(0, m.start() - 12) : m.start()]
                if re.search(r"\b(not|no|nahi)\s+$", prefix):
                    continue
                candidates.append((m.start(), val))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0])
        return candidates[-1][1]

    @staticmethod
    def _extract_documents(
        lower: str,
        *,
        current_question: str | None,
        yes_no: bool | None,
    ) -> bool | None:
        doc_mentioned = bool(
            re.search(
                r"(?:\b(original\s+(?:property\s+)?(?:documents?|papers?)|title\s+deed|registry|kagaz|documents?|papers?)\b|दस्तावेज़|कागज़|ओरिजिनल)",
                lower,
            )
        )
        if doc_mentioned:
            if re.search(
                r"(?:\b(no|not\s+available|unavailable|don'?t\s+have|dont\s+have|missing|lost|mortgaged|nahi\s+hai|photocopy)\b|नहीं\s+हैं|खो\s+गए)",
                lower,
            ):
                return False
            if re.search(
                r"(?:\b(yes|have|available|with\s+me|hai|rakhe\s+hain|haan)\b|हैं|उपलब्ध)",
                lower,
            ):
                return True
        if current_question == "original_documents_available" and yes_no is not None:
            return yes_no
        return None

    @staticmethod
    def _extract_occupation(lower: str) -> Occupation | None:
        candidates: list[tuple[int, Occupation]] = []
        for pattern, val in (
            (
                r"(?:\b(salaried|salary|job|service|naukri)\b|सैलरीड|नौकरी)",
                Occupation.SALARIED,
            ),
            (
                r"(?:\b(self[\s-]*employed|business|vyapar|shopkeeper|entrepreneur)\b|सेल्फ[\s-]*एम्प्लॉयड|व्यापार)",
                Occupation.SELF_EMPLOYED,
            ),
        ):
            for m in re.finditer(pattern, lower):
                prefix = lower[max(0, m.start() - 12) : m.start()]
                if re.search(r"\b(not|no|nahi)\s+$", prefix):
                    continue
                candidates.append((m.start(), val))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0])
        return candidates[-1][1]

    @staticmethod
    def _extract_income_mode(lower: str) -> IncomeMode | None:
        candidates: list[tuple[int, IncomeMode]] = []
        for pattern, val in (
            (
                r"(?:\b(bank(?:\s+account)?|neft|imps|upi|cheque|direct\s+deposit|khate\s+mein|khata)\b|बैंक|खाते\s+में)",
                IncomeMode.BANK,
            ),
            (
                r"(?:\b(cash|nakad|haath\s+mein)\b|नकद|कैश)",
                IncomeMode.CASH,
            ),
        ):
            for m in re.finditer(pattern, lower):
                prefix = lower[max(0, m.start() - 12) : m.start()]
                if re.search(r"\b(not|no|nahi)\s+$", prefix):
                    continue
                candidates.append((m.start(), val))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0])
        return candidates[-1][1]

    @staticmethod
    def _extract_tenure(lower: str) -> int | None:
        matches = list(
            re.finditer(r"(\d{1,2})\s*(?:years?|yrs?|yr|saal|साल)\b", lower)
        )
        if matches:
            return int(matches[-1].group(1))

        # Support spelled-out tenure ("ten years", "paanch saal")
        for word, num in _WORD_NUMBERS.items():
            if re.search(rf"\b{re.escape(word)}\s*(?:years?|yrs?|yr|saal)\b", lower):
                return num
        return None

    @staticmethod
    def _normalize_word_numbers(lower: str) -> str:
        """Replace spelled-out Indian/English numbers before currency units."""
        text = lower
        for word, num in sorted(_WORD_NUMBERS.items(), key=lambda kv: -len(kv[0])):
            text = re.sub(
                rf"\b{re.escape(word)}\b(?=\s*(?:crores?|karod|cr|lakhs?|lacs?|lakh|lac|लाख|करोड़))",
                str(num),
                text,
            )
        return text

    @staticmethod
    def _extract_amounts(
        lower: str,
        *,
        current_question: str | None,
    ) -> dict[str, Decimal]:
        """Extract monetary amounts and map them to loan amount or market value."""
        results: dict[str, Decimal] = {}
        normalized = FieldExtractor._normalize_word_numbers(lower)
        amount_pattern = re.compile(
            r"(?:₹|rs\.?|inr)?\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(crores?|karod|cr|lakhs?|lacs?|lakh|lac|l|k|thousand|लाख|करोड़)?(?=\s|[,.;!?]|$)"
        )

        parsed_mentions: list[tuple[int, int, Decimal]] = []
        for m in amount_pattern.finditer(normalized):
            trailing = normalized[m.end() : m.end() + 10]
            if re.match(r"^\s*(?:years?|yrs?|yr|saal|साल)\b", trailing):
                continue
            raw_num = m.group(1).replace(",", "")
            unit = (m.group(2) or "").lower()
            try:
                num = Decimal(raw_num)
            except InvalidOperation:
                continue

            if unit in {"crore", "crores", "karod", "cr", "करोड़"}:
                value = num * Decimal(10000000)
            elif unit in {"lakh", "lakhs", "lac", "lacs", "l", "लाख"}:
                value = num * Decimal(100000)
            elif unit in {"k", "thousand"}:
                value = num * Decimal(1000)
            else:
                if num < Decimal(10000):
                    continue
                value = num

            parsed_mentions.append((m.start(), m.end(), value))

        if not parsed_mentions:
            return results

        for start, end, val in parsed_mentions:
            # Split clauses on punctuation and conjunctions ("and", "aur", "और")
            clause_breaks = [
                m.end()
                for m in re.finditer(r"[,;.]|\band\b|\baur\b|और", normalized)
            ]
            clause_start = max([b for b in clause_breaks if b <= start], default=0)
            clause_end = min(
                [b for b in clause_breaks if b >= end],
                default=len(normalized),
            )
            window = normalized[clause_start:clause_end]
            is_market = bool(
                re.search(
                    r"(?:\b(market\s+value|valuation|worth|property\s+value|keemat|estimated)\b|मार्केट\s+वैल्यू|कीमत)",
                    window,
                )
            )
            is_loan = bool(
                re.search(
                    r"(?:\b(loan|borrow|need|require|chahiye|amount|funding)\b|लोन|चाहिए)",
                    window,
                )
            )
            if is_market and not is_loan:
                results["estimated_market_value"] = val
            elif is_loan and not is_market:
                results["requested_loan_amount"] = val
            elif current_question in {"requested_loan_amount", "estimated_market_value"}:
                results[current_question] = val

        return results
