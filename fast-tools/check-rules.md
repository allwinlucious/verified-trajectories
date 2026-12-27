Five rules for the check of the new design, in force from now on; build the interface so that they can be kept:

1. Unknown means no. A comparison with NaN, an overflow, an underflow, an operand outside the range of a bound: the check refuses, and a clause says so. No clause may become true because a case cannot be reached or a value is not described.
2. Correct is not enough: a check that always refuses keeps every promise and is worthless. So a proved clause or, where that is too hard, a test with a fixed limit says for which answers the check must say yes, and how often the exact path runs is measured in CI.
3. For each clause of the check, write the silly program that also meets it (always no, always the old answer, a time of 0, the way ignored). Clauses that let one through get stronger; the program stays as an attack.
4. Every wrong answer that a version of the prototype ever gave is kept with its input, beside the right one, as a case that the check must refuse. Each case is "refused", "accepted" or "missed", and "missed" fails the build. The refusal has to come from the clause that is meant, not from an unrelated error.
5. If a wrong answer ever gets through in a test or on a machine, the clause is repaired as well as the program.

For rule 4 I need something from you that only you have: the inputs on which earlier versions of your prototype gave a wrong answer (the 66 restarted groups with 1.2 to 1.9 times the allowed end error, and every other fault that you found and fixed), each with the wrong answer and the right one. Write them to ~/pc-sessions/speed/wrong-answers.txt as exact numbers, with a line on what was wrong. If they are gone, find them again with the old version of the file, if you still have it. One more thing to look at while you compare Rattle with C++: does Rattle drop a bounds or overflow check where a proof shows that it cannot fail, and if not, can the code be written so that there is none?
Go on with your task.
