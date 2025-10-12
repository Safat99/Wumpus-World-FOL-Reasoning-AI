from wumpus.puzzle_parser import PuzzleParser
from wumpus.knowledge_base import KnowledgeBase
from wumpus.inference_engine import InferenceEngine
from wumpus.output_writer import OutputWriter
from wumpus.knowledge_base_fol import KnowledgeBaseFOL, KBConfig
from wumpus.inference_engine_fol import InferenceEngineFOL

class MainApplication:
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.parser = None
        self.kb = None
        self.rules = None
        self.engine = None
        self.writer = None
        self.result = None
        self.trace = None
    
    # step 1: parse input
    def load_puzzle(self):
        print(f"----- Loading puzzle from: {self.file_path} -------")
        self.parser = PuzzleParser().parse_file(self.file_path)
        return self.parser
    
    # step 2: build knowledge base
    def setup_knowledge_base(self):
        print("---- Building Knowledge Base -----")
        
        # pass grid_size and arrows so the KB/engine know K
        # self.kb = KnowledgeBase(self.parser.path, self.parser.grid_size, self.parser.num_of_arrows)
        # self.rules = self.kb.get_rules()
        
        cfg = KBConfig(grid_size=self.parser.grid_size, arrows=self.parser.num_of_arrows)
        self.kb = KnowledgeBaseFOL(self.parser.path, cfg)
        
        return self.kb
        
    # Step 3: run Inference Engine
    def run_inference(self):
        print("------ Running Inference Engine ----------")
        # self.engine = InferenceEngine(self.kb, self.parser.grid_size, self.parser.query)
        self.engine = InferenceEngineFOL(self.kb.get_clauses(), self.parser.grid_size, self.parser.query)
        self.result, self.trace = self.engine.solve_query()
        return self.result, self.trace

    # Step 4: output results
    def display_output(self):
        print("--------- Writing output -----------")
        self.writer = OutputWriter(self.result, self.trace)
        self.writer.write_console()
        
    # entry point
    def run(self):
        """Run the full Wumpus reasoning pipeline."""
        self.load_puzzle()
        self.setup_knowledge_base()
        self.run_inference()
        self.display_output()
        print("\n Inference completed successfully.")

    

if __name__ == "__main__":
    app = MainApplication("data/sample.txt")
    app.run()