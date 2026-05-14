import requests
import json

url = "https://api.alquran.cloud/v1/quran/quran-uthmani"

response = requests.get(url)
data = response.json()

sourates = {}

for sourate in data["data"]["surahs"]:
    nom = sourate["englishName"]

    sourates[nom] = {
        "numero": sourate["number"],
        "nom_ar": sourate["name"],
        "ayat": [a["text"] for a in sourate["ayahs"]]
    }

with open("warsh_data.py", "w", encoding="utf-8") as f:
    f.write('"""\\nالقرآن الكريم كامل\\n"""\\n\\n')
    f.write("SOURATES_WARSH = ")
    f.write(json.dumps(sourates, ensure_ascii=False, indent=4))

    f.write("""

def get_sourate_warsh(nom: str) -> dict:
    return SOURATES_WARSH.get(nom, {})


def get_ayat_warsh(nom: str) -> list:
    return SOURATES_WARSH.get(nom, {}).get('ayat', [])


def get_texte_complet_warsh(nom: str) -> str:
    return ' '.join(get_ayat_warsh(nom))
""")

print("warsh_data.py créé avec succès")