STATUS=ERROR
sby -f tiny.q1.sby > /dev/null && STATUS=$(awk '{print $1}' tiny.q1/status)
echo $STATUS > status
case $STATUS in
    PASS)
        echo "Proved equivalence of partition 'tiny.q1' using strategy 'pdr'"
    ;;
    FAIL)
        echo "Could not prove equivalence of partition 'tiny.q1' using strategy 'pdr': partitions not equivalent"
    ;;
    UNKNOWN)
        echo "Could not prove equivalence of partition 'tiny.q1' using strategy 'pdr': equivalence unknown"
    ;;
    TIMEOUT)
        echo "Could not prove equivalence of partition 'tiny.q1' using strategy 'pdr': timeout"
    ;;
    *)
        cat tiny.q1/ERROR 2> /dev/null
        echo "Execution of strategy 'pdr' on partition 'tiny.q1' encountered an error."
        echo "More details can be found in '/mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit/reports/project_completion_20261030/eqy_controls/corrupted_pdr_amend_run/strategies/tiny.q1/pdr/tiny.q1/logfile.txt'."
        exit 1
    ;;
esac
exit 0

