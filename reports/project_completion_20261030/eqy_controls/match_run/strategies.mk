.DEFAULT_GOAL := all

strategies/tiny.q1/sat/status:
	@echo "Running strategy 'sat' on 'tiny.q1'.."
	@bash -c "cd strategies/tiny.q1/sat; source run.sh"

strategies/tiny.q0/sat/status:
	@echo "Running strategy 'sat' on 'tiny.q0'.."
	@bash -c "cd strategies/tiny.q0/sat; source run.sh"

strategies/tiny.o/sat/status:
	@echo "Running strategy 'sat' on 'tiny.o'.."
	@bash -c "cd strategies/tiny.o/sat; source run.sh"

.PHONY: all summary
all: strategies/tiny.o/sat/status strategies/tiny.q0/sat/status strategies/tiny.q1/sat/status
	$(MAKE) -f strategies.mk summary
summary:
	@rc=0 ; \
	while read f; do \
		p=$${f#strategies/} ; p=$${p%/*/status} ; \
		if grep -q "PASS" $$f ; then \
			echo "* Successfully proved equivalence of partition $$p" ; \
		else \
			echo "* Failed to prove equivalence of partition $$p" ; rc=1 ; \
		fi ; \
	done < summary_targets.list ; \
	if [ "$$rc" -eq 0 ] ; then \
		echo "* Successfully proved designs equivalent" ; \
	fi
