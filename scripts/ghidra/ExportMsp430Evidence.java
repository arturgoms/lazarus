// Export compact, read-only evidence from one Ghidra headless program.
//@category Analysis

import java.io.File;
import java.io.PrintWriter;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.symbol.Reference;

public class ExportMsp430Evidence extends GhidraScript {

    @Override
    public void run() throws Exception {
        if (currentProgram == null) {
            throw new IllegalStateException("No imported program is active");
        }
        String[] args = getScriptArgs();
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: ExportMsp430Evidence <output-directory>"
            );
        }

        File outputDirectory = new File(args[0]);
        if (!outputDirectory.isDirectory() && !outputDirectory.mkdirs()) {
            throw new IllegalStateException(
                "Cannot create output directory: " + outputDirectory
            );
        }

        writeProgramSummary(new File(outputDirectory, "program.txt"));
        writeVectors(new File(outputDirectory, "vectors.csv"));
        writeInstructions(new File(outputDirectory, "instructions.csv"));
        writeFunctions(new File(outputDirectory, "functions.csv"));
        writeReferences(new File(outputDirectory, "references.csv"));
        println("Evidence exported to " + outputDirectory.getAbsolutePath());
    }

    private void writeProgramSummary(File output) throws Exception {
        try (PrintWriter writer = new PrintWriter(output, "UTF-8")) {
            writer.println("program\t" + currentProgram.getName());
            writer.println("language\t" + currentProgram.getLanguageID());
            writer.println("compiler_spec\t" + currentProgram.getCompilerSpec().getCompilerSpecID());
            writer.println("memory_block_count\t" + currentProgram.getMemory().getBlocks().length);
            writer.println("entry_points");
            currentProgram.getSymbolTable().getExternalEntryPointIterator().forEachRemaining(
                address -> writer.println("entry\t" + address)
            );
            writer.println("memory_blocks");
            for (MemoryBlock block : currentProgram.getMemory().getBlocks()) {
                writer.println(
                    "block\t" + block.getName() + "\t" + block.getStart() + "\t" +
                    block.getEnd() + "\t" + block.getSize() + "\t" +
                    block.isInitialized() + "\t" + block.isExecute()
                );
            }
            writer.println("instruction_count\t" + countInstructions());
            writer.println("function_count\t" + currentProgram.getFunctionManager().getFunctionCount());
        }
    }

    private long countInstructions() {
        long count = 0;
        InstructionIterator iterator =
            currentProgram.getListing().getInstructions(true);
        while (iterator.hasNext()) {
            iterator.next();
            count++;
        }
        return count;
    }

    private void writeVectors(File output) throws Exception {
        try (PrintWriter writer = new PrintWriter(output, "UTF-8")) {
            writer.println(
                "vector_address\tfile_offset\tstored_word\ttarget_address" +
                "\ttarget_in_image\ttarget_is_instruction"
            );
            currentProgram.getSymbolTable().getExternalEntryPointIterator()
                .forEachRemaining(address -> {
                    MemoryBlock block = currentProgram.getMemory().getBlock(address);
                    String fileOffset = "";
                    String storedWord = "";
                    String target = "";
                    boolean targetInImage = false;
                    boolean targetIsInstruction = false;
                    if (block != null && block.contains(address) &&
                        block.contains(address.add(1))) {
                        fileOffset = Long.toHexString(
                            address.subtract(block.getStart())
                        );
                        try {
                            int value = Short.toUnsignedInt(
                                currentProgram.getMemory().getShort(address)
                            );
                            storedWord = Integer.toHexString(value);
                            Address destination = address.getAddressSpace()
                                .getAddress(value);
                            target = destination.toString();
                            targetInImage = currentProgram.getMemory()
                                .contains(destination);
                            targetIsInstruction =
                                currentProgram.getListing()
                                    .getInstructionAt(destination) != null;
                        }
                        catch (Exception exception) {
                            printerr(
                                "Could not read vector at " + address + ": " +
                                exception.getMessage()
                            );
                        }
                    }
                    writer.println(
                        address + "\t" + fileOffset + "\t" + storedWord + "\t" +
                        target + "\t" + targetInImage + "\t" +
                        targetIsInstruction
                    );
                });
        }
    }

    private void writeInstructions(File output) throws Exception {
        try (PrintWriter writer = new PrintWriter(output, "UTF-8")) {
            writer.println("address\tfile_offset\tlength\tmnemonic\tflow_type");
            InstructionIterator iterator =
                currentProgram.getListing().getInstructions(true);
            while (iterator.hasNext()) {
                monitor.checkCancelled();
                Instruction instruction = iterator.next();
                MemoryBlock block = currentProgram.getMemory().getBlock(
                    instruction.getAddress()
                );
                String fileOffset = block == null
                    ? ""
                    : Long.toHexString(
                        instruction.getAddress().subtract(block.getStart())
                    );
                writer.println(
                    instruction.getAddress() + "\t" + fileOffset + "\t" +
                    instruction.getLength() + "\t" +
                    clean(instruction.getMnemonicString()) + "\t" +
                    instruction.getFlowType()
                );
            }
        }
    }

    private void writeFunctions(File output) throws Exception {
        try (PrintWriter writer = new PrintWriter(output, "UTF-8")) {
            writer.println("entry\tname\tbody_start\tbody_end\tinstruction_count");
            FunctionIterator iterator =
                currentProgram.getFunctionManager().getFunctions(true);
            while (iterator.hasNext()) {
                monitor.checkCancelled();
                Function function = iterator.next();
                long instructionCount = 0;
                InstructionIterator body =
                    currentProgram.getListing().getInstructions(
                        function.getBody(), true
                    );
                while (body.hasNext()) {
                    body.next();
                    instructionCount++;
                }
                writer.println(
                    function.getEntryPoint() + "\t" + clean(function.getName()) +
                    "\t" + function.getBody().getMinAddress() + "\t" +
                    function.getBody().getMaxAddress() + "\t" +
                    instructionCount
                );
            }
        }
    }

    private void writeReferences(File output) throws Exception {
        try (PrintWriter writer = new PrintWriter(output, "UTF-8")) {
            writer.println(
                "from\tto\ttype\toperand_index\tinside_image" +
                "\ttarget_is_instruction"
            );
            InstructionIterator iterator =
                currentProgram.getListing().getInstructions(true);
            while (iterator.hasNext()) {
                monitor.checkCancelled();
                Instruction instruction = iterator.next();
                for (Reference reference : instruction.getReferencesFrom()) {
                    Address destination = reference.getToAddress();
                    writer.println(
                        instruction.getAddress() + "\t" + destination + "\t" +
                        reference.getReferenceType() + "\t" +
                        reference.getOperandIndex() + "\t" +
                        currentProgram.getMemory().contains(destination) + "\t" +
                        (currentProgram.getListing().getInstructionAt(destination) != null)
                    );
                }
            }
        }
    }

    private String clean(String value) {
        return value.replace('\t', ' ').replace('\n', ' ').replace('\r', ' ');
    }
}
