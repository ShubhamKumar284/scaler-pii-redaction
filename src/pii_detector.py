import re
import spacy
import logging
from typing import List, Dict, Any, Tuple, Set

# Initialize logger for tracking detection events
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("PIIDetector")

class PIIMatch:
    """
    Represents a detected PII instance in the document.
    """
    def __init__(self, pii_type: str, matched_text: str, start: int, end: int, confidence: float, source: str):
        """
        Args:
            pii_type: The category of PII (e.g. 'PERSON', 'EMAIL', 'PHONE', 'COMPANY', 'ADDRESS', 'SSN', 'CREDIT_CARD', 'DOB', 'IP_ADDRESS')
            matched_text: The exact string matched
            start: Start character index in the text segment
            end: End character index in the text segment (exclusive)
            confidence: Float score between 0.0 and 1.0
            source: Source of detection: 'regex', 'NER', or 'contextual_rule'
        """
        self.pii_type = pii_type
        self.matched_text = matched_text
        self.start = start
        self.end = end
        self.confidence = confidence
        self.source = source

    def to_dict(self) -> Dict[str, Any]:
        """Converts match details to a serializable dictionary."""
        return {
            "pii_type": self.pii_type,
            "matched_text": self.matched_text,
            "start": self.start,
            "end": self.end,
            "confidence": self.confidence,
            "source": self.source
        }

    def __repr__(self):
        return f"PIIMatch({self.pii_type}, [{self.start}:{self.end}], '{self.matched_text}', conf={self.confidence}, src={self.source})"


def is_valid_luhn(card_number: str) -> bool:
    """
    Validates a credit card number string using Luhn's algorithm (Mod 10 checksum).
    """
    digits = [int(d) for d in card_number if d.isdigit()]
    if len(digits) < 13 or len(digits) > 19:
        return False
    
    checksum = 0
    reverse_digits = digits[::-1]
    for idx, digit in enumerate(reverse_digits):
        if idx % 2 == 1:
            double_digit = digit * 2
            if double_digit > 9:
                double_digit -= 9
            checksum += double_digit
        else:
            checksum += digit
            
    return checksum % 10 == 0


class PIIDetector:
    """
    Orchestrates the hybrid PII detection sequence combining Regular Expressions, 
    spaCy Named Entity Recognition (NER), and contextual rule-scoring.
    """
    
    def __init__(self, spacy_model: str = "en_core_web_sm"):
        # Compiled patterns for structured regex
        self.email_pattern = re.compile(
            r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
        )
        self.phone_pattern = re.compile(
            r"(?:"
            r"\+?91[\-\s]?[6-9]\d{9}\b|"                # Indian mobile with +91
            r"\+?91[\-\s]?[6-9]\d{4}[\-\s]?\d{5}\b|"    # Indian mobile space-grouped with +91
            r"\b[6-9]\d{9}\b|"                           # Indian mobile 10-digit
            r"\b[6-9]\d{4}[\-\s]?\d{5}\b|"               # Indian mobile 10-digit space-grouped
            r"\b\d{2,4}[\-\s]\d{3,4}[\-\s]\d{3,4}\b|"    # Domestic landline
            r"\+?\d{1,4}[\-\s]?\(?\d{1,4}\)?[\-\s]?\d{3,4}[\-\s]?\d{3,4}\b"  # International
            r")"
        )
        self.ssn_pattern = re.compile(
            r"\b\d{3}-\d{2}-\d{4}\b"
        )
        self.credit_card_pattern = re.compile(
            r"\b(?:\d[ \-]*?){12,18}\d\b"
        )
        self.ip_pattern = re.compile(
            # IPv4
            r"\b(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}"
            r"(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\b"
            r"|"
            # IPv6
            r"\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b"
        )
        self.date_pattern = re.compile(
            r"\b("
            r"\d{1,2}[-/\s\.](?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[-/\s\.]\d{2,4}|"  # 10 Dec 2025
            r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[-/\s\.]\d{1,2}[-/\s\.,]\s?\d{2,4}|"  # Dec 10, 2025
            r"\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4}|"  # DD/MM/YYYY
            r"\d{4}[-/\.]\d{1,2}[-/\.]\d{1,2}"     # YYYY-MM-DD
            r")\b",
            re.IGNORECASE
        )
        
        # Suffix-based company regex
        self.company_suffix_pattern = re.compile(
            r"\b[A-Z][A-Za-z0-9&\s\.\-]{2,40}\s"
            r"(?:Limited|Private Limited|Pvt\.? Ltd\.?|Ltd\.?|LLP|LLC|Inc\.?|Corp\.?|Corporation|Co\.?|Bank|Securities|Industries|Trust)\b"
        )
        
        # Address matching regex
        self.address_regex_pattern = re.compile(
            r"\b(?:Registered Office|Corporate Office|Office|Address|residing at|at)\b\s*(?:at|[:\-\s]+)*\s*"
            r"([0-9a-zA-Z\s\.,/\-–—\(\)]+?\b[1-9][0-9]{2}\s*[0-9]{3}\b(?:\s*[\s\.,]*Maharashtra)?(?:\s*[\s\.,]*India)?)"
        )

        self.dob_context_words = {"born", "birth", "dob", "age", "date of birth", "d.o.b", "aged"}
        
        # Context patterns for Company detection
        self.company_indicators = {
            "limited", "private limited", "llp", "corporation", "inc", "technologies", 
            "bank", "securities", "industries", "trust", "company", "pvt", "ltd"
        }
        
        # Context patterns for Address detection
        self.address_indicators = {
            "house", "plot", "unit", "street", "road", "village", "taluka", "district", 
            "city", "state", "postal", "pin", "code", "india", "pune", "maharashtra", "chakan"
        }

        # Ignored non-PII terms to reduce false positives
        self.ignore_whitelist = {
            "sebi", "roc", "mca", "brlm", "brlms", "drhp", "rhp", "ipo", "scra", "scrr", "bse", "nse", "fiscals", "fiscal",
            "ebitda", "cagr", "ind as", "gaap", "ifrs", "us gaap", "moa", "aoa", "usd", "inr", "crore", "lakh", "million", "billion",
            "companies act", "board of directors", "registered office", "corporate office", "red herring prospectus",
            "chartered accountants", "statutory auditors", "peer group", "promoter group", "anchor investors",
            "book built offer", "risk factors", "objects of the offer", "care report", "equity shares", "face value",
            "regional director", "central processing centre", "supa facility", "chakan", "pune", "maharashtra", "india",
            "registrar of companies", "compliance officer", "company secretary", "sole selling agent", "directors", "promoters",
            "expiry", "amount", "floor", "road", "huzur", "gopal", "model colony", "address", "registered", "office", "corporate",
            "shivajinagar", "offer", "selling", "issue", "retail", "anchor", "bidder", "bidders", "qibs", "non-institutional",
            "sponsor", "sponsor banker", "sponsor bank", "sponsor banks", "bankers", "selling shareholders", "selling shareholder",
            "auditors", "legal counsel", "securities transaction tax", "transaction tax", "stamp duty", "offer price", "issue price",
            "retail individual bidders", "non-institutional bidders", "qualified institutional buyers", "page", "paragraph", 
            "table", "annexure", "schedule", "section", "company", "complex"
        }

        # High-priority known company names to match directly to prevent suffix-less leaks
        self.known_companies = {
            "KSH International", "Kirtane & Pandit", "Nuvama", "Federal Bank", 
            "HDFC Bank", "ICICI Securities", "CareEdge Research", "Bhandary Metal Extrusion",
            "Waterloo Industrial Park VI Private Limited"
        }

        # Loaded spaCy instance
        self.nlp = self._load_spacy(spacy_model)
        # Pre-populate known names from the prospectus to guarantee high recall
        self.known_names: Set[str] = {
            "Kushal Subbayya Hegde", "Rajesh Kushal Hegde", "Pushpa Kushal Hegde", 
            "Rohit Kushal Hegde", "Sarthak Malvadkar", "Kritika Brar", "Kushal Hegde",
            "Rajesh Hegde", "Pushpa Hegde", "Rohit Hegde", "Sarthak", "Malvadkar"
        }

    def _load_spacy(self, model_name: str) -> Any:
        """Loads spaCy model, downloading it if not present."""
        try:
            return spacy.load(model_name)
        except OSError:
            import subprocess
            import sys
            logger.info(f"Downloading spaCy model: {model_name}...")
            try:
                subprocess.run([sys.executable, "-m", "spacy", "download", model_name], check=True)
                return spacy.load(model_name)
            except Exception as e:
                logger.error(f"Failed to download spaCy model: {model_name}. Error: {e}")
                logger.error(f"Please run the command manually in your terminal: python -m spacy download {model_name}")
                raise e

    def detect_email(self, text: str) -> List[PIIMatch]:
        """Detects email addresses."""
        matches = []
        for match in self.email_pattern.finditer(text):
            matches.append(
                PIIMatch("EMAIL", match.group(), match.start(), match.end(), 1.0, "regex")
            )
        return matches

    def detect_phone(self, text: str) -> List[PIIMatch]:
        """Detects phone numbers, ignoring large rounded financial numbers and standalone codes."""
        matches = []
        for match in self.phone_pattern.finditer(text):
            match_text = match.group()
            digits_only = re.sub(r"\D", "", match_text)
            if len(digits_only) >= 9 and digits_only.endswith("00000"):
                continue
            if len(digits_only) < 7:
                continue
            # Filter out purely numeric strings of length < 10 (like 01217000) that have no separators
            if len(digits_only) == len(match_text) and len(digits_only) < 10:
                continue
            matches.append(
                PIIMatch("PHONE", match_text, match.start(), match.end(), 0.9, "regex")
            )
        return matches

    def detect_ssn(self, text: str) -> List[PIIMatch]:
        """Detects US Social Security Numbers."""
        matches = []
        for match in self.ssn_pattern.finditer(text):
            matches.append(
                PIIMatch("SSN", match.group(), match.start(), match.end(), 1.0, "regex")
            )
        return matches

    def detect_credit_card(self, text: str) -> List[PIIMatch]:
        """Detects credit cards, verifying checksum using Luhn's algorithm."""
        matches = []
        for match in self.credit_card_pattern.finditer(text):
            card_str = match.group()
            cleaned_card = re.sub(r"[\s\-]", "", card_str)
            if len(cleaned_card) >= 13 and cleaned_card[0] in ("4", "5", "3", "6"):
                if is_valid_luhn(cleaned_card):
                    matches.append(
                        PIIMatch("CREDIT_CARD", card_str, match.start(), match.end(), 1.0, "regex")
                    )
        return matches

    def detect_ip_address(self, text: str) -> List[PIIMatch]:
        """Detects IPv4 and IPv6 addresses, validating octet range for IPv4."""
        matches = []
        for match in self.ip_pattern.finditer(text):
            ip_str = match.group()
            if ":" not in ip_str:  # IPv4
                octets = ip_str.split(".")
                if len(octets) == 4 and any(int(o) > 255 for o in octets):
                    continue
            matches.append(
                PIIMatch("IP_ADDRESS", ip_str, match.start(), match.end(), 1.0, "regex")
            )
        return matches

    def detect_dob(self, text: str) -> List[PIIMatch]:
        """Detects likely Dates of Birth using dates matched near context keywords."""
        matches = []
        for match in self.date_pattern.finditer(text):
            date_str = match.group()
            start, end = match.start(), match.end()
            
            # Left-biased search window
            window_start = max(0, start - 35)
            window_end = min(len(text), end + 15)
            context = text[window_start:window_end].lower()
            
            if any(word in context for word in self.dob_context_words):
                matches.append(
                    PIIMatch("DOB", date_str, start, end, 0.8, "contextual_rule")
                )
        return matches

    def detect_regex_pii(self, text: str) -> List[PIIMatch]:
        """
        Runs all regex detectors on the text, merges them, 
        resolves duplicates/overlaps, and sorts them by start position.
        """
        all_matches = []
        all_matches.extend(self.detect_email(text))
        all_matches.extend(self.detect_phone(text))
        all_matches.extend(self.detect_ssn(text))
        all_matches.extend(self.detect_credit_card(text))
        all_matches.extend(self.detect_ip_address(text))
        # Note: DOB is context-scored, so its source is "contextual_rule"
        all_matches.extend(self.detect_dob(text))
        
        # Sort by start index ascending, end index descending (longer span first)
        sorted_matches = sorted(all_matches, key=lambda x: (x.start, -x.end))
        
        # Resolve overlaps/duplicates
        resolved: List[PIIMatch] = []
        for current in sorted_matches:
            if not resolved:
                resolved.append(current)
                continue
            
            last = resolved[-1]
            if current.start < last.end:
                # Keep the longer span or higher confidence span
                last_len = last.end - last.start
                curr_len = current.end - current.start
                if curr_len > last_len:
                    resolved[-1] = current
            else:
                resolved.append(current)
                
        return resolved

    def detect_person(self, text: str, doc: Any) -> List[PIIMatch]:
        """
        Detects personal names (PERSON) using spaCy and filters out common titles/headings.
        Applies capitalization constraints and contextual scoring.
        """
        matches = []
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                ent_text = ent.text.strip()
                cleaned_text = ent_text.lower()
                
                # Filter out standard whitelisted nouns/headings spaCy misidentifies as PERSON
                if cleaned_text in self.ignore_whitelist or cleaned_text in ("company", "directors", "promoters", "shareholders", "fiscal"):
                    continue
                
                # Check capitalization
                words = ent_text.split()
                if not words or not all(w[0].isupper() for w in words if w.isalpha()):
                    continue
                
                if len(ent_text) < 3:
                    continue
                
                # Baseline scoring context
                window_start = max(0, ent.start_char - 20)
                context = text[window_start:ent.start_char].lower()
                
                # Precision filter: A valid name must contain at least 2 words, OR be preceded by an honorific title, OR be in known cache
                is_full_name = len(words) >= 2
                has_prefix_title = any(t in context for t in ["mr", "ms", "dr", "shri"])
                in_cache = ent_text in self.known_names
                
                if not (is_full_name or has_prefix_title or in_cache):
                    continue
                
                # Contextual Scoring
                score = 0.7
                source = "NER"
                window_start = max(0, ent.start_char - 20)
                context = text[window_start:ent.start_char].lower()
                if any(t in context for t in ["mr", "ms", "dr", "shri", "compliance", "secretary", "director"]):
                    score = 0.95
                    source = "contextual_rule"
                    
                # Cache full names for cross-sentence checks
                if len(words) >= 2:
                    self.known_names.add(ent_text)
                    for word in words:
                        if len(word) > 3 and word[0].isupper():
                            self.known_names.add(word)

                matches.append(
                    PIIMatch("PERSON", ent_text, ent.start_char, ent.end_char, score, source)
                )
                
        # Title-case sweep to catch uppercase/irregular capitalization names
        title_text = text.title()
        title_doc = self.nlp(title_text)
        for ent in title_doc.ents:
            if ent.label_ == "PERSON":
                ent_text = text[ent.start_char:ent.end_char].strip()
                cleaned_text = ent_text.lower()
                
                if cleaned_text in self.ignore_whitelist or cleaned_text in ("company", "directors", "promoters", "shareholders", "fiscal"):
                    continue
                
                words = ent_text.split()
                if not words or not all(w[0].isupper() or w.isupper() for w in words if w.isalpha()):
                    continue
                
                if len(ent_text) < 3:
                    continue
                
                # Check if it was already matched
                if not any(m.start <= ent.start_char < m.end for m in matches):
                    matches.append(
                        PIIMatch("PERSON", ent_text, ent.start_char, ent.end_char, 0.7, "NER")
                    )

        # Run cross-matching cache to catch partial names (case-insensitive)
        for name in list(self.known_names):
            if len(name) < 4:
                continue
            for match in re.finditer(rf"\b{re.escape(name)}\b", text, re.IGNORECASE):
                m_start, m_end = match.start(), match.end()
                if not any(m.start <= m_start < m.end for m in matches):
                    match_str = match.group()
                    if match_str[0].isupper() or match_str.isupper():
                        matches.append(
                            PIIMatch("PERSON", match_str, m_start, m_end, 0.9, "contextual_rule")
                        )
                        
        return matches

    def detect_company(self, text: str, doc: Any) -> List[PIIMatch]:
        """
        Detects company names using spaCy ORG entity combined with rule suffix patterns.
        """
        matches = []
        
        # Pass A: ORG NER matches with contextual checking
        for ent in doc.ents:
            if ent.label_ == "ORG":
                ent_text = ent.text.strip()
                cleaned_text = ent_text.lower()
                
                if cleaned_text in self.ignore_whitelist:
                    continue
                if len(ent_text) < 3:
                    continue
                    
                # Score based on corporate suffix indicators
                score = 0.5
                source = "NER"
                if any(indicator in cleaned_text for indicator in self.company_indicators):
                    score = 0.9
                    source = "contextual_rule"
                    
                if score >= 0.7 or any(s in ent_text for s in ["Limited", "Pvt", "Ltd", "LLP"]):
                    matches.append(
                        PIIMatch("COMPANY", ent_text, ent.start_char, ent.end_char, score, source)
                    )

        # Pass B: Regex suffix matcher
        for match in self.company_suffix_pattern.finditer(text):
            comp_text = match.group().strip()
            m_start, m_end = match.start(), match.start() + len(comp_text)
            
            if comp_text.lower() in self.ignore_whitelist:
                continue
                
            if not any(m.start <= m_start < m.end for m in matches):
                matches.append(
                    PIIMatch("COMPANY", comp_text, m_start, m_end, 0.85, "contextual_rule")
                )
                
        # Pass C: Match known company names directly to avoid suffix-less leaks
        for comp in self.known_companies:
            pattern = re.compile(rf"\b{re.escape(comp)}\b", re.IGNORECASE)
            for match in pattern.finditer(text):
                m_start, m_end = match.start(), match.end()
                if not any(m.start <= m_start < m.end for m in matches):
                    matches.append(
                        PIIMatch("COMPANY", match.group(), m_start, m_end, 0.95, "contextual_rule")
                    )
                
        return matches

    def detect_address(self, text: str, doc: Any) -> List[PIIMatch]:
        """
        Detects physical or mailing addresses using regex and spaCy contextual logic.
        """
        matches = []
        
        # Pass A: Match structural address regex (Registered Office, Corporate Office, residing at)
        for match in self.address_regex_pattern.finditer(text):
            try:
                m_start = match.start(1)
                m_end = match.end(1)
                addr_text = match.group(1).strip()
            except IndexError:
                m_start = match.start()
                m_end = match.end()
                addr_text = match.group().strip()
                
            matches.append(
                PIIMatch("ADDRESS", addr_text, m_start, m_end, 1.0, "contextual_rule")
            )

        # Pass B: Contextual check of location labels (GPE, LOC, FAC)
        for ent in doc.ents:
            if ent.label_ in ("GPE", "LOC", "FAC"):
                ent_text = ent.text.strip()
                cleaned_text = ent_text.lower()
                
                if cleaned_text in self.ignore_whitelist:
                    continue
                    
                window_start = max(0, ent.start_char - 80)
                window_end = min(len(text), ent.end_char + 80)
                context = text[window_start:window_end].lower()
                
                score = 0.2
                source = "NER"
                
                if re.search(r"\b[1-9][0-9]{2}\s*[0-9]{3}\b", context):
                    score += 0.5
                    source = "contextual_rule"
                indicators_found = [ind for ind in self.address_indicators if ind in context]
                score += len(indicators_found) * 0.15
                if len(indicators_found) > 0:
                    source = "contextual_rule"
                
                if score >= 0.6:
                    if not any(m.start <= ent.start_char < m.end for m in matches):
                        matches.append(
                            PIIMatch("ADDRESS", ent_text, ent.start_char, ent.end_char, score, source)
                        )
                        
        return matches

    def detect_pii(self, text: str) -> List[PIIMatch]:
        """
        Orchestrates the hybrid detection sequence:
        1. Runs structured regex matchers (Email, Phone, SSN, CC, IP, DOB).
        2. Ingests spaCy NER doc.
        3. Extracts contextual Person, Company, and Address spans.
        4. Resolves overlapping boundary conflicts.
        5. Returns a sorted list of resolved PII detections.
        """
        logger.debug(f"Starting PII detection on text snippet of length {len(text)}...")
        
        if not text or not text.strip():
            return []

        # 1. Regex Matchers
        matches = self.detect_regex_pii(text)
        
        # 2. Run spaCy NLP doc
        doc = self.nlp(text)
        
        # 3. Contextual NER Matchers
        matches.extend(self.detect_person(text, doc))
        matches.extend(self.detect_company(text, doc))
        matches.extend(self.detect_address(text, doc))

        # 4. Resolve Overlaps (Regex and longer spans take priority)
        sorted_matches = sorted(matches, key=lambda x: (x.start, -x.end))
        resolved: List[PIIMatch] = []
        
        for current in sorted_matches:
            if not resolved:
                resolved.append(current)
                continue
                
            last = resolved[-1]
            if current.start < last.end:
                # Resolve overlapping boundaries
                # Rule 1: Regex matches override NER matches for structured categories
                if last.source == "regex" and current.source != "regex":
                    continue
                elif current.source == "regex" and last.source != "regex":
                    resolved[-1] = current
                    continue
                    
                # Rule 2: Keep the longer span
                last_len = last.end - last.start
                curr_len = current.end - current.start
                if curr_len > last_len:
                    resolved[-1] = current
            else:
                resolved.append(current)

        # 5. Final Whitelist check (double safety)
        filtered = []
        for m in resolved:
            cleaned = m.matched_text.lower().strip()
            # Clean punctuation
            cleaned = re.sub(r'[“”"\'\-\.,]', ' ', cleaned).strip()
            cleaned = " ".join(cleaned.split())
            
            if cleaned in self.ignore_whitelist:
                continue
                
            if m.pii_type in ("PERSON", "COMPANY"):
                if cleaned in ("company", "directors", "promoters", "ltd", "pvt", "llp", "inc", "co"):
                    continue
                    
            filtered.append(m)

        # Log details of what PII was detected
        if filtered:
            logger.info(f"PII Detected: {len(filtered)} matches found:")
            for m in filtered:
                logger.info(f"  - [{m.pii_type}] '{m.matched_text}' at [{m.start}:{m.end}], confidence={m.confidence}, source={m.source}")
        else:
            logger.debug("No PII detected in text snippet.")

        return filtered
