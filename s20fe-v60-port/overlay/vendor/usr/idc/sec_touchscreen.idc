# S20 FE port: Samsung Zinitix touchscreen under the LG framework.
# LG's BezellessGripSuppressionFilter (ViewRootImpl input stage) classifies fingers by
# tool major/minor; Samsung's contact sizes never pass it. Report contact size as 0
# (the grip filter is also turned off through lge-res config_grip_filter_version=0).
device.internal = 1
touch.deviceType = touchScreen
touch.orientationAware = 1
touch.size.calibration = geometric
touch.size.scale = 0
touch.size.bias = 0
touch.size.isSummed = 0
touch.pressure.calibration = none
touch.orientation.calibration = none
