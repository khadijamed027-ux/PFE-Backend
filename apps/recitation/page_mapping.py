PAGE_MAPPING = {

    ("Al-Faatiha", 1): 1,
    ("Al-Faatiha", 2): 1,
    ("Al-Faatiha", 3): 1,
    ("Al-Faatiha", 4): 1,
    ("Al-Faatiha", 5): 1,
    ("Al-Faatiha", 6): 1,
    ("Al-Faatiha", 7): 1,

}
def get_page(sourate: str, ayah: int) -> int:
    return PAGE_MAPPING.get((sourate, ayah), 1)