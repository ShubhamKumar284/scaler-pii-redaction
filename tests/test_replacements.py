import pytest
import re
from src.replacement_generator import ReplacementGenerator
from src.pii_detector import is_valid_luhn

def test_replacement_consistency():
    generator = ReplacementGenerator(seed=100)
    
    # Consistent mapping check
    name = "Kushal Hegde"
    rep1 = generator.generate_replacement("PERSON", name)
    rep2 = generator.generate_replacement("PERSON", name)
    
    assert rep1 == rep2
    assert rep1 != name
    
    # Different inputs get different replacements
    name2 = "Sarthak Malvadkar"
    rep3 = generator.generate_replacement("PERSON", name2)
    assert rep3 != rep1

def test_case_preservation():
    generator = ReplacementGenerator()
    
    # UPPERCASE
    upper = "KUSHAL HEGDE"
    rep_upper = generator.generate_replacement("PERSON", upper)
    assert rep_upper.isupper() is True
    
    # lowercase
    lower = "ksh.ipo@nuvama.com"
    rep_lower = generator.generate_replacement("EMAIL", lower)
    assert rep_lower.islower() is True
    
    # Title Case
    title = "Sarthak Malvadkar"
    rep_title = generator.generate_replacement("PERSON", title)
    assert all(w[0].isupper() for w in rep_title.split() if w[0].isalpha())

def test_dob_format_preservation():
    generator = ReplacementGenerator(seed=120)
    
    # Month DD, YYYY
    dob1 = "July 30, 1979"
    rep1 = generator.generate_replacement("DOB", dob1)
    assert "," in rep1
    parts1 = rep1.split()
    assert len(parts1) == 3
    assert parts1[0][0].isupper()
    assert parts1[2].isdigit() and len(parts1[2]) == 4
    
    # DD-AbbrMonth-YYYY
    dob2 = "30-Jul-1979"
    rep2 = generator.generate_replacement("DOB", dob2)
    assert "-" in rep2
    parts2 = rep2.split("-")
    assert len(parts2) == 3
    assert len(parts2[1]) == 3
    assert len(parts2[2]) == 4

def test_credit_card_luhn_preservation():
    generator = ReplacementGenerator()
    original_cc = "4111-1111-1111-1111"
    rep_cc = generator.generate_replacement("CREDIT_CARD", original_cc)
    
    # Check separator structure
    assert "-" in rep_cc
    parts = rep_cc.split("-")
    assert len(parts) == 4
    assert all(len(p) == 4 and p.isdigit() for p in parts)
    
    # Check Luhn validation passes
    digits = re.sub(r"\D", "", rep_cc)
    assert is_valid_luhn(digits) is True

def test_safe_ip_ranges():
    generator = ReplacementGenerator()
    
    # IPv4 Documentation checks (RFC 5737 TEST-NET ranges)
    original_ip = "192.168.1.1"
    rep_ip = generator.generate_replacement("IP_ADDRESS", original_ip)
    
    # Must be in one of the TEST-NET ranges
    assert any(rep_ip.startswith(prefix) for prefix in ["192.0.2.", "198.51.100.", "203.0.113."])
    
    # IPv6 Documentation checks (RFC 3849 prefix 2001:db8::/32)
    original_ipv6 = "2001:0db8:85a3:0000:0000:8a2e:0370:7334"
    rep_ipv6 = generator.generate_replacement("IP_ADDRESS", original_ipv6)
    assert rep_ipv6.startswith("2001:db8:")
