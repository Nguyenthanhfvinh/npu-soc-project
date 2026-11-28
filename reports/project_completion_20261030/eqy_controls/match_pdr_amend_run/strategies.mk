.DEFAULT_GOAL := all

strategies/tiny.q0/pdr/status:
	@echo "Running strategy 'pdr' on 'tiny.q0'.."
	@bash -c "cd strategies/tiny.q0/pdr; source run.sh"

strategies/tiny.q1/pdr/status:
	@echo "Running strategy 'pdr' on 'tiny.q1'.."
	@bash -c "cd strategies/tiny.q1/pdr; source run.sh"

strategies/tiny.o/pdr/status:
	@echo "Running strategy 'pdr' on 'tiny.o'.."
	@bash -c "cd strategies/tiny.o/pdr; source run.sh"

.PHONY: all summary
all: strategies/tiny.o/pdr/status strategies/tiny.q0/pdr/status strategies/tiny.q1/pdr/status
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
