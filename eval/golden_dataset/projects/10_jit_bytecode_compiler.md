# Project: Bytecode JIT Execution Engine & Register Allocator
**Status:** Completed  
**Primary Language:** C++  
**Domain:** Compilers, Virtual Machines & Systems Optimization  

## Architectural Overview
Engineered a lightweight just-in-time (JIT) bytecode compiler and execution runtime compiling dynamic scripting instructions into native x86-64 machine code via LLVM backend libraries.

## Technical Specifications
- Designed SSA-based (Static Single Assignment) intermediate representation (IR) with linear scan register allocation.
- Implemented dead code elimination, loop-invariant code motion, and function inlining optimization passes.
- Designed custom generational garbage collector using bump-pointer allocation and card table write barriers.

## Production Metrics & Engineering Tradeoffs
- Accelerated computational loop execution speed by 11.4x compared to the baseline bytecode interpreter.
- Reduced GC pause times from 42ms to 2.8ms by scoping minor garbage collection to young generational memory regions.
- Minimized JIT compilation memory overhead to less than 12MB total heap for long-running batch jobs.
