import random, time

PAGE_SIZE = 4096
VIRTUAL_PAGES_COUNT = 100
PHYSICAL_PAGES_COUNT = 10
SWAP_PAGES = {}


class Page:
    def __init__(self, vpn):
        self.vpn = vpn
        self.data = bytearray(random.getrandbits(8) for _ in range(PAGE_SIZE))
        self.present = False
        self.paged_in_memory = False
        self.modifed = False
        self.last_access_time = time.time()
        self.reference_bit = 0
        self.valid = True

    def access(self):
        self.last_access_time = time.time()
        self.reference_bit = 1


class PageTable:
    def __init__(self, num_pages):
        self.pages = [Page(vpn) for vpn in range(num_pages)]

    def get_page(self, vpn):
        if 0 <= vpn < len(self.pages):
            return self.pages[vpn]
        else:
            raise IndexError(f"({time.time()}) Страница({vpn=}) не существует")


class MemoryManager:
    def __init__(self, num_virtual_pages, num_physical_pages):
        self.page_table = PageTable(num_virtual_pages)
        self.physical_memory = {}
        self.physical_pages_limit = num_physical_pages

        self.clock_hand = 0
        self.pages_list = self.page_table.pages
        self.clock_pointer = 0

    def access_page(self, vpn):
        page: Page = self.page_table.get_page(vpn)
        if page.present:
            print(f"Страница {vpn} уже в памяти")
            page.access()
        else:
            print(f"Page fault при обращении к виртуальной странице {vpn}")
            self.page_fault(page)

    def page_fault(self, page):
        if len(self.physical_memory) >= self.physical_pages_limit:
            evicted_page = self.evict_page()
            print(f"Страница {evicted_page.vpn} вытеснена на swap")
        self.load_page(page)

    def load_page(self, page):
        page.present = True
        page.paged_in_memory = True
        self.reference_bit = 1
        self.physical_memory[page.vpn] = page
        print(f"Страница {page.vpn} загружена в физическую память")

    def evict_page(self):
        while True:
            indx = self.clock_pointer % len(self.pages_list)
            page = self.pages_list[indx]
            self.clock_pointer += 1

            if page.present:
                if page.reference_bit == 0:
                    self.save_to_swap(page)
                    del self.physical_memory[page.vpn]
                    page.present = False
                    page.paged_in_memory = False
                    return page
                else:
                    page.reference_bit = 0

    def save_to_swap(self, page):
        SWAP_PAGES[page.vpn] = page.data
        print(f"Страница {page.vpn} сохранена в swap")

    def validate_pages(self):
        for page in self.pages_list:
            if not page.valid:
                print(f"Обнаружена поврежденная страница {page.vpn}!")

    def dump_memory_state(self):
        print(f"\n=== Текущее состояние памяти ===")
        print("В физической памяти:")
        for vpn in self.physical_memory:
            print(f"|- {vpn=}")
        print("\nВ swap:")
        for vpn in SWAP_PAGES:
            print(f"|- {vpn=}")
        print("===============================\n")


def main():
    manager = MemoryManager(num_virtual_pages=VIRTUAL_PAGES_COUNT,
                            num_physical_pages=PHYSICAL_PAGES_COUNT)
    for _ in range(30):
        vpn = random.randint(0, VIRTUAL_PAGES_COUNT - 1)
        manager.access_page(vpn)

    manager.validate_pages()
    manager.dump_memory_state()

if __name__ == "__main__":
    main()