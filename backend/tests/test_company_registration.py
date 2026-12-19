import pytest

from app.api.company.registration import registration_kpp


@pytest.mark.parametrize("kpp", [None, "", "770701001"])
def test_ip_never_inherits_kpp(kpp):
    assert registration_kpp("ИП", "770708389516", "326770000000016", kpp) == ""


@pytest.mark.parametrize("inn, ogrn", [
    ("7707083895", "326770000000016"),
    ("770708389516", "3267700000000"),
    ("770708389516", "32677000000001A"),
])
def test_ip_requires_personal_identifiers(inn, ogrn):
    with pytest.raises(ValueError):
        registration_kpp("ИП", inn, ogrn, None)


def test_company_requires_kpp():
    with pytest.raises(ValueError):
        registration_kpp("ООО", "7707083895", "1027700132197", "")
    assert registration_kpp("ООО", "7707083895", "1027700132197", "770701003") == "770701003"
