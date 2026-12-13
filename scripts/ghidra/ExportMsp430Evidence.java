// Export compact, read-only evidence from one Ghidra headless program.
//@category Analysis

import java.io.File;
import java.io.IOException;
import java.io.PrintWriter;
import java.util.StringJoiner;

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
            checkOutput(writer, output);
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
            writer.println("vector_address,file_offset,stored_word,target_address," +
                "target_in_image,target_is_instruction");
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
                    writeCsvRow(
                        writer, address, fileOffset, storedWord, target,
                        targetInImage, targetIsInstruction
                    );
                });
            checkOutput(writer, output);
        }
    }

    private void writeInstructions(File output) throws Exception {
        try (PrintWriter writer = new PrintWriter(output, "UTF-8")) {
            writer.println("address,file_offset,length,mnemonic,flow_type");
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
                writeCsvRow(
                    writer, instruction.getAddress(), fileOffset,
                    instruction.getLength(), instruction.getMnemonicString(),
                    instruction.getFlowType()
                );
            }
            checkOutput(writer, output);
        }
    }

    private void writeFunctions(File output) throws Exception {
        try (PrintWriter writer = new PrintWriter(output, "UTF-8")) {
            writer.println("entry,name,body_start,body_end,instruction_count");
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
                writeCsvRow(
                    writer, function.getEntryPoint(), function.getName(),
                    function.getBody().getMinAddress(), function.getBody().getMaxAddress(),
                    instructionCount
                );
            }
            checkOutput(writer, output);
        }
    }

    private void writeReferences(File output) throws Exception {
        try (PrintWriter writer = new PrintWriter(output, "UTF-8")) {
            writer.println("from,to,type,operand_index,inside_image,target_is_instruction");
            InstructionIterator iterator =
                currentProgram.getListing().getInstructions(true);
            while (iterator.hasNext()) {
                monitor.checkCancelled();
                Instruction instruction = iterator.next();
                for (Reference reference : instruction.getReferencesFrom()) {
                    Address destination = reference.getToAddress();
                    writeCsvRow(
                        writer, instruction.getAddress(), destination,
                        reference.getReferenceType(), reference.getOperandIndex(),
                        currentProgram.getMemory().contains(destination),
                        (currentProgram.getListing().getInstructionAt(destination) != null)
                    );
                }
            }
            checkOutput(writer, output);
        }
    }

    private void writeCsvRow(PrintWriter writer, Object... fields) {
        StringJoiner row = new StringJoiner(",");
        for (Object field : fields) {
            String value = field == null ? "" : field.toString();
            row.add("\"" + value.replace("\"", "\"\"") + "\"");
        }
        writer.println(row);
    }

    private void checkOutput(PrintWriter writer, File output) throws IOException {
        if (writer.checkError()) {
            throw new IOException("Could not write evidence file: " + output);
        }
    }
}
