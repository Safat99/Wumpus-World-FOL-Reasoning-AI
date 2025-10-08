class OutputWriter:
    def __init__(self, result, trace):
        self.result = result
        self.trace = trace

    def write_console(self):
        print("==== REASONING TRACE ====")
        for line in self.trace:
            print(line)
        print(f"\n Final Resolution: {self.result}\n")