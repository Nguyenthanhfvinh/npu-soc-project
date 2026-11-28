# Definitional proc to organize widgets for parameters.
proc init_gui { IPINST } {
  ipgui::add_param $IPINST -name "Component_Name"
  #Adding Page
  set Page_0 [ipgui::add_page $IPINST -name "Page 0"]
  ipgui::add_param $IPINST -name "CLK_FREQ_HZ" -parent ${Page_0}
  ipgui::add_param $IPINST -name "DMA_ADDR_BITS" -parent ${Page_0}
  ipgui::add_param $IPINST -name "DMA_FIRST" -parent ${Page_0}
  ipgui::add_param $IPINST -name "DMA_LAST" -parent ${Page_0}


}

proc update_PARAM_VALUE.CLK_FREQ_HZ { PARAM_VALUE.CLK_FREQ_HZ } {
	# Procedure called to update CLK_FREQ_HZ when any of the dependent parameters in the arguments change
}

proc validate_PARAM_VALUE.CLK_FREQ_HZ { PARAM_VALUE.CLK_FREQ_HZ } {
	# Procedure called to validate CLK_FREQ_HZ
	return true
}

proc update_PARAM_VALUE.DMA_ADDR_BITS { PARAM_VALUE.DMA_ADDR_BITS } {
	# Procedure called to update DMA_ADDR_BITS when any of the dependent parameters in the arguments change
}

proc validate_PARAM_VALUE.DMA_ADDR_BITS { PARAM_VALUE.DMA_ADDR_BITS } {
	# Procedure called to validate DMA_ADDR_BITS
	return true
}

proc update_PARAM_VALUE.DMA_FIRST { PARAM_VALUE.DMA_FIRST } {
	# Procedure called to update DMA_FIRST when any of the dependent parameters in the arguments change
}

proc validate_PARAM_VALUE.DMA_FIRST { PARAM_VALUE.DMA_FIRST } {
	# Procedure called to validate DMA_FIRST
	return true
}

proc update_PARAM_VALUE.DMA_LAST { PARAM_VALUE.DMA_LAST } {
	# Procedure called to update DMA_LAST when any of the dependent parameters in the arguments change
}

proc validate_PARAM_VALUE.DMA_LAST { PARAM_VALUE.DMA_LAST } {
	# Procedure called to validate DMA_LAST
	return true
}


proc update_MODELPARAM_VALUE.CLK_FREQ_HZ { MODELPARAM_VALUE.CLK_FREQ_HZ PARAM_VALUE.CLK_FREQ_HZ } {
	# Procedure called to set VHDL generic/Verilog parameter value(s) based on TCL parameter value
	set_property value [get_property value ${PARAM_VALUE.CLK_FREQ_HZ}] ${MODELPARAM_VALUE.CLK_FREQ_HZ}
}

proc update_MODELPARAM_VALUE.DMA_ADDR_BITS { MODELPARAM_VALUE.DMA_ADDR_BITS PARAM_VALUE.DMA_ADDR_BITS } {
	# Procedure called to set VHDL generic/Verilog parameter value(s) based on TCL parameter value
	set_property value [get_property value ${PARAM_VALUE.DMA_ADDR_BITS}] ${MODELPARAM_VALUE.DMA_ADDR_BITS}
}

proc update_MODELPARAM_VALUE.DMA_FIRST { MODELPARAM_VALUE.DMA_FIRST PARAM_VALUE.DMA_FIRST } {
	# Procedure called to set VHDL generic/Verilog parameter value(s) based on TCL parameter value
	set_property value [get_property value ${PARAM_VALUE.DMA_FIRST}] ${MODELPARAM_VALUE.DMA_FIRST}
}

proc update_MODELPARAM_VALUE.DMA_LAST { MODELPARAM_VALUE.DMA_LAST PARAM_VALUE.DMA_LAST } {
	# Procedure called to set VHDL generic/Verilog parameter value(s) based on TCL parameter value
	set_property value [get_property value ${PARAM_VALUE.DMA_LAST}] ${MODELPARAM_VALUE.DMA_LAST}
}

