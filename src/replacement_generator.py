import re
import random
from datetime import datetime, timedelta
from faker import Faker
from typing import Dict

class ReplacementGenerator:
    """
    Generates realistic, synthetically replacement values for detected PII categories.
    Maintains a persistent mapping cache to ensure consistency and matches style/case formats.
    """
    
    def __init__(self, seed: int = 42):
        """
        Initializes the synthetic generators and sets up consistent caching.
        
        Args:
            seed: Random seed to ensure deterministic generation for test runs.
        """
        self.seed = seed
        # Seed both random and Faker to ensure deterministic outputs
        random.seed(seed)
        Faker.seed(seed)
        
        # Use en_IN locale for realistic Indian names/addresses matching the RHP document context
        self.fake_in = Faker("en_IN")
        self.fake_us = Faker("en_US")
        
        # Consistent mapping cache: lowercase_original -> synthetic_value
        self.cache: Dict[str, str] = {}

    def generate_replacement(self, pii_type: str, original_text: str) -> str:
        """
        Generates or retrieves a consistent, realistic synthetic replacement for the PII text.
        Preserves original capitalization casing and approximate formatting.
        
        Args:
            pii_type: The PII category (e.g. 'PERSON', 'EMAIL', 'PHONE', etc.)
            original_text: The original PII text detected.
            
        Returns:
            str: The replacement synthetic value.
        """
        cleaned_key = original_text.strip().lower()
        
        if cleaned_key in self.cache:
            return self._match_casing(original_text, self.cache[cleaned_key])
            
        # Generate new replacement based on category
        replacement = self._generate_synthetic_value(pii_type, original_text)
        self.cache[cleaned_key] = replacement
        
        return self._match_casing(original_text, replacement)

    def _generate_synthetic_value(self, pii_type: str, original_text: str) -> str:
        """
        Generates mock values based on PII category.
        """
        category = pii_type.upper()
        
        if category == "PERSON":
            return self.fake_in.name()
            
        elif category == "EMAIL":
            return self.fake_in.email()
            
        elif category == "PHONE":
            # Preserve format structural separator (hyphens, spaces)
            if "-" in original_text:
                parts = original_text.split("-")
                if len(parts) == 2:
                    return f"{parts[0]}-{random.randint(10000000, 99999999)}"
            return f"+91 {random.randint(70000, 99999)} {random.randint(10000, 99999)}"
            
        elif category == "COMPANY":
            # Preserve corporate suffixes if present in the original name
            suffix = ""
            for s in [" Private Limited", " Pvt. Ltd.", " Limited", " Ltd.", " LLP", " Inc.", " Corp."]:
                if original_text.lower().endswith(s.lower()):
                    suffix = s
                    break
            
            base_company = self.fake_in.company()
            if suffix:
                for s in [" and Sons", " Ltd", " Group", " PLC", " LLC", " Inc", " & Sons"]:
                    base_company = base_company.replace(s, "")
                return f"{base_company.strip()}{suffix}"
            return base_company
            
        elif category == "ADDRESS":
            addr = self.fake_in.address().replace("\n", ", ")
            # Try to preserve 6-digit Indian PIN codes
            pin_match = re.search(r"\b[1-9][0-9]{5}\b", original_text)
            if pin_match:
                new_pin = str(random.randint(110001, 850001))
                addr = re.sub(r"\b[1-9][0-9]{5}\b", new_pin, addr) or f"{addr} – {new_pin}"
            return addr
            
        elif category == "SSN":
            return f"{random.randint(100, 999)}-{random.randint(10, 99)}-{random.randint(1000, 9999)}"
            
        elif category == "CREDIT_CARD":
            # Generate test cards that are Luhn-compliant but clearly fake test ranges
            # Standard test Visa starts with 4111-1111-1111
            suffix_digits = f"{random.randint(1000, 9999)}"
            card_draft = f"411111111111{suffix_digits}"
            # Check checksum and adjust last digit to pass Luhn if necessary
            for i in range(10):
                test_card = card_draft[:-1] + str(i)
                # Verify mod 10 checksum
                digits = [int(d) for d in test_card]
                checksum = 0
                for idx, digit in enumerate(digits[::-1]):
                    if idx % 2 == 1:
                        val = digit * 2
                        checksum += val - 9 if val > 9 else val
                    else:
                        checksum += digit
                if checksum % 10 == 0:
                    # Match separators
                    if "-" in original_text:
                        return f"{test_card[0:4]}-{test_card[4:8]}-{test_card[8:12]}-{test_card[12:16]}"
                    return test_card
            return "4111-1111-1111-1111"
            
        elif category == "IP_ADDRESS":
            # Use safe RFC-mandated documentation-only ranges
            # RFC 5737: TEST-NET-1 (192.0.2.0/24), TEST-NET-2 (198.51.100.0/24), TEST-NET-3 (203.0.113.0/24)
            if ":" in original_text:
                # IPv6 RFC 3849 documentation prefix: 2001:db8::/32
                return f"2001:db8:85a3:0000:0000:8a2e:{random.randint(1000, 9999)}:{random.randint(1000, 9999)}"
            else:
                doc_prefix = random.choice(["192.0.2", "198.51.100", "203.0.113"])
                return f"{doc_prefix}.{random.randint(1, 254)}"
            
        elif category == "DOB":
            return self._generate_synthetic_dob(original_text)
            
        return f"[REDACTED_{category}]"

    def _generate_synthetic_dob(self, original_text: str) -> str:
        """Parses original date string format and generates a fake DOB formatted the same way."""
        # Generate random date between 1955 and 2005
        start_date = datetime(1955, 1, 1)
        end_date = datetime(2005, 12, 31)
        days_between = (end_date - start_date).days
        random_days = random.randint(0, days_between)
        fake_date = start_date + timedelta(days=random_days)
        
        # Format matching
        if any(m in original_text for m in ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]):
            year_len = 4 if len(re.findall(r"\b\d{4}\b", original_text)) > 0 else 2
            has_full_month = any(m in original_text for m in ["January", "February", "March", "April", "August", "September", "October", "November", "December"])
            month_fmt = "%B" if (has_full_month or "july" in original_text.lower() or "june" in original_text.lower()) else "%b"
            
            sep = " "
            for s in ["-", "/", ".", ", "]:
                if s in original_text:
                    sep = s
                    break
            
            words = [w.strip() for w in re.split(r'[-/\s\.,]+', original_text) if w.strip()]
            if words and words[0].isdigit():
                fmt = f"%d{sep}{month_fmt}{sep}%Y" if year_len == 4 else f"%d{sep}{month_fmt}{sep}%y"
            else:
                if "," in original_text:
                    fmt = f"{month_fmt} %d, %Y" if year_len == 4 else f"{month_fmt} %d, %y"
                else:
                    fmt = f"{month_fmt}{sep}%d{sep}%Y" if year_len == 4 else f"{month_fmt}{sep}%d{sep}%y"
            
            try:
                return fake_date.strftime(fmt)
            except Exception:
                pass
                
        for sep in ["/", "-", "."]:
            if sep in original_text:
                parts = original_text.split(sep)
                if len(parts) == 3:
                    if len(parts[0]) == 4: # YYYY-MM-DD
                        return fake_date.strftime(f"%Y{sep}%m{sep}%d")
                    else: # DD/MM/YYYY
                        year_len = len(parts[2])
                        y_fmt = "%Y" if year_len == 4 else "%y"
                        return fake_date.strftime(f"%d{sep}%m{sep}{y_fmt}")
                        
        return fake_date.strftime("%B %d, %Y")

    def _match_casing(self, original: str, replacement: str) -> str:
        """Matches the capitalization style of the original string (upper, lower, title)."""
        stripped = original.strip()
        if not stripped:
            return replacement
            
        if stripped.isupper():
            return replacement.upper()
        elif stripped.islower():
            return replacement.lower()
        elif stripped.istitle() or (len(stripped.split()) > 1 and all(w[0].isupper() for w in stripped.split() if w and w[0].isalpha())):
            words = replacement.split()
            return " ".join(w.capitalize() for w in words)
        return replacement
