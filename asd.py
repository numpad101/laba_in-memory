import random, time

PAGE_SIZE = 4096
VIRTUAL_PAGES_COUNT = 100
PHYSICAL_PAGES_COUNT = 10
SWAP_PAGES = {}


class SlottedPage:
    def __init__(self, vpn):
        self.vpn = vpn
        self.present = False
        self.paged_in_memory = False
        self.modifed = False
        self.last_access_time = time.time()
        self.reference_bit = 0
        self.valid = True

        self.size = PAGE_SIZE
        self.data = bytearray(self.size)
        self.slots = [] # {'offset': int, 'length': int, 'active': bool}
        self.free_space_pointer = 0

    def insert_record(self, record_bytes):
        record_size = len(record_bytes)
        if self._has_space(record_size):
            offset = self.free_space_pointer
            self.data[offset:offset+record_size] = record_bytes
            self.slots.append({"offset": offset, "length": record_size, "active": True})
            self.free_space_pointer += record_size
            return len(self.slots) - 1
        else:
            return None

    def delete_record(self, slot_id):
        print(f"Удаление: слот {slot_id}, размер: {len(self.slots)}")
        if slot_id < 0 or slot_id >= len(self.slots):
            print(f"Ошибка: {slot_id=} вне диапазона. Размер: {len(self.slots)}")
            return False
        slot = self.slots[slot_id]
        if slot["active"]:
            slot["active"] = False
            return True
        return False

    def update_record(self, slot_id, new_bytes):
        if 0 <= slot_id < len(self.slots):
            slot = self.slots[slot_id]
            if not slot["active"]:
                return False
            new_size = len(new_bytes)

            if new_size <= slot["length"]:
                self.data[slot["offset"]:slot["offset"]+new_size] = new_bytes
                slot['length'] = new_size
                return True
            else:
                new_slot_id = self.insert_record(new_bytes)
                if new_slot_id is None:
                    return False
                self.delete_record(slot_id)
                return True
        return False

    def get_record(self, slot_id):
        if 0 <= slot_id < len(self.slots):
            slot = self.slots[slot_id]
            if slot["active"]:
                return bytes(self.data[slot["offset"]:slot["offset"]+slot["length"]])
        return None

    def _has_space(self, record_size):
        total_used = sum(s["length"] for s in self.slots if s["active"])
        return total_used + record_size <= self.size

    def access(self):
        self.last_access_time = time.time()
        self.reference_bit = 1


class HeapFile:
    def __init__(self, num_pages, vpn_offset=0):
        self.pages = []
        self.vpn_offset = vpn_offset
        for _ in range(num_pages):
            self.pages.append(SlottedPage(vpn_offset))
            vpn_offset += 1

    def insert(self, record_bytes):
        for page_id, page in enumerate(self.pages):
            slot_id = page.insert_record(record_bytes)
            if slot_id is not None:
                return (page_id, slot_id)

        new_page = SlottedPage(self.pages[-1].vpn + 1 if self.pages else 0)
        slot_id = new_page.insert_record(record_bytes)
        self.pages.append(new_page)
        return (new_page.vpn, slot_id)

    def delete(self, record_id):
        vpn, slot_id = record_id
        page = self.get_page(vpn)
        if page:
            page.delete_record(slot_id)

    def update(self, record_id, new_bytes):
        vpn, slot_id = record_id
        page = self.get_page(vpn)

        if page:
            return page.update_record(slot_id, new_bytes)
        return False

    def find(self, record_id):
        vpn, slot_id = record_id
        page = self.get_page(vpn)
        if page:
            return page.get_record(slot_id)
        return False

    def get_page(self, vpn):
        for page in self.pages:
            if page.vpn == vpn:
                return page
        return None

class PageTable:
    def __init__(self, num_virtual_pages):
        self.pages = []
        self.num_virtual_pages = num_virtual_pages
        for vpn in range(num_virtual_pages):
            self.pages.append({"vpn": vpn, "present": False, "page": None})

    def get_page(self, vpn):
        for entry in self.pages:
            if entry["vpn"] == vpn:
                if not entry["present"]:
                    entry["page"] = SlottedPage(vpn)
                    self.pages[vpn]["present"] = True
                return entry["page"]
        return None


class MemoryManager:
    def __init__(self, num_virtual_pages, num_physical_pages):
        self.page_table = PageTable(num_virtual_pages)
        self.physical_memory = {}  # key: vpn, value: page
        self.physical_pages_limit = num_physical_pages

        self.clock_hand = 0
        self.pages_list = self.page_table.pages
        self.clock_pointer = 0

    def access_page(self, vpn):
        page: SlottedPage = self.page_table.get_page(vpn)
        if page is not None:
            if page.present:
                print(f"Страница {vpn} уже в памяти")
                page.access()
            else:
                print(f"Page fault при обращении к виртуальной странице {vpn}")
                self.page_fault(page)

    def page_fault(self, page):
        if page is not None:
            if len(self.physical_memory) >= self.physical_pages_limit:
                evicted_page = self.evict_page()
                print(f"Страница {evicted_page.vpn} вытеснена на swap")
            self.load_page(page)

    def load_page(self, page):
        if page is not None:
            page.present = True
            page.paged_in_memory = True
            self.reference_bit = 1
            self.physical_memory[page.vpn] = page
            print(f"Страница {page.vpn} загружена в физическую память")

    def evict_page(self):
        while True:
            indx = self.clock_pointer % len(self.pages_list)
            page_entry = self.pages_list[indx]
            self.clock_pointer += 1
            page = page_entry['page']
            if page is not None:
                if page.present:
                    if page.reference_bit == 0:
                        # вытесняем
                        self.save_to_swap(page)
                        del self.physical_memory[page.vpn]
                        page.present = False
                        page.paged_in_memory = False
                        return page
                    else:
                        page.reference_bit = 0

    def save_to_swap(self, page):
        SWAP_PAGES[page.vpn] = bytes(page.data)  # сохраняем копию данных
        print(f"Страница {page.vpn} сохранена в swap")

    def validate_pages(self):
        for page_entry in self.pages_list:
            page = page_entry['page']
            if page is not None:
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
    heap = HeapFile(num_pages=VIRTUAL_PAGES_COUNT)
    for _ in range(20):
        operation = input("enter operation: ") #random.choice(["insert", "update", "delete"])
        vpn = int(input("vpn = ")) #random.randint(0, VIRTUAL_PAGES_COUNT - 1)

        if operation == "insert":
            data = bytes([random.randint(0, 255) for _ in range(25)])
            record_id = heap.insert(data)
            print(f"Insert({vpn=}): {record_id=}, {data=}")
        elif operation == "update":
            record_id = (vpn, int(input("enter record_id(0 <= id <= 3): "))) #(vpn, random.randint(0, 4))
            new_data = bytes([random.randint(0, 255) for _ in range(25)])
            result = heap.update(record_id, new_data)
            print(f"Update({record_id=}): {result=}, {new_data=}")
        elif operation == "delete":
            record_id = (vpn, random.randint(0, 4))
            heap.delete(record_id)
            print(f"Delete({record_id=})")
        print("--------------")

if __name__ == "__main__":
    main()