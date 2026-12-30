class Library:
    def __init__(self):
        self.books = {}
        self.loans = {}

    def add(self, title, copies=1):
        if not title.strip() or copies < 1:
            raise ValueError("invalid book")
        self.books[title] = self.books.get(title, 0) + copies

    def borrow(self, user, title):
        if self.books.get(title, 0) == 0:
            raise LookupError("not available")
        borrowed = self.loans.setdefault(user, [])
        if len(borrowed) >= 3 or title in borrowed:
            raise PermissionError("loan not allowed")
        self.books[title] -= 1
        borrowed.append(title)

    def give_back(self, user, title):
        if title not in self.loans.get(user, []):
            raise LookupError("no such loan")
        self.loans[user].remove(title)
        self.books[title] += 1