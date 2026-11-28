yosys -ql run.log run.ys
if grep "SAT temporal induction proof finished - model found for base case: FAIL!" run.log > /dev/null ; then
	echo FAIL > status
	echo "Could not prove equivalence of partition 'tiny.q0' using strategy 'sat'"
elif grep "Reached maximum number of time steps -> proof failed." run.log > /dev/null ; then
	echo UNKNOWN > status
	echo "Could not prove equivalence of partition 'tiny.q0' using strategy 'sat'"
elif grep "Induction step proven: SUCCESS!" run.log > /dev/null ; then
	echo PASS > status
	echo "Proved equivalence of partition 'tiny.q0' using strategy 'sat'"
else
	echo ERROR > status
	echo "Execution of strategy 'sat' on partition 'tiny.q0' encountered an error.
Details can be found in '/mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/reports/project_completion_20261030/eqy_controls/corrupted_no_async_run/strategies/tiny.q0/sat/run.log'."
	exit 1
fi
exit 0

