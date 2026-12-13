// Leave entry-point symbols in place for the control run.
//@category Analysis

import ghidra.app.script.GhidraScript;
import ghidra.app.plugin.core.disassembler.EntryPointAnalyzer;

public class DisableEntryPointAnalysis extends GhidraScript {
    @Override
    public void run() throws Exception {
        setAnalysisOption(currentProgram, EntryPointAnalyzer.NAME, "false");
    }
}
