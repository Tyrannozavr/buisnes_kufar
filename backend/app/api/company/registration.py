"""Registration details shared by company creation and profile updates."""

import re


def registration_kpp(company_type: str, inn: str, ogrn: str, kpp: str | None) -> str:
    if company_type == "ИП":
        if not re.fullmatch(r"[0-9]{12}", inn):
            raise ValueError("ИНН ИП должен содержать 12 цифр")
        if not re.fullmatch(r"[0-9]{15}", ogrn):
            raise ValueError("ОГРНИП должен содержать 15 цифр")
        # companies.kpp is NOT NULL. No placeholder tax code for individuals.
        return ""
    if not re.fullmatch(r"[0-9]{10}", inn) or not re.fullmatch(r"[0-9]{13}", ogrn):
        raise ValueError("Для организации укажите ИНН из 10 цифр и ОГРН из 13 цифр")
    if not kpp or len(kpp.strip()) != 9:
        raise ValueError("КПП организации должен содержать 9 символов")
    return kpp.strip()
