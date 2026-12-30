// SPDX-License-Identifier: GPL-2.0
/*
 * Fan speed sensor for the Acer Aspire E5-573 (board ZORO_BH). Read-only.
 *
 * The registers are not documented by Acer. They were found by recording the
 * embedded controller at idle, under CPU load and while cooling down.
 */
#include <linux/acpi.h>
#include <linux/dmi.h>
#include <linux/err.h>
#include <linux/hwmon.h>
#include <linux/module.h>
#include <linux/platform_device.h>

#define DRV_NAME	"e5573_fan"
#define EC_FAN_HI	0x5c	/* RPM, big endian */
#define EC_FAN_LO	0x5d

static struct platform_device *pdev;

static int fan_get(long *val)
{
	u8 hi, lo, again;
	int i, ret;

	/* The bytes are read one at a time: retry if the high one changed. */
	for (i = 0; i < 3; i++) {
		ret = ec_read(EC_FAN_HI, &hi);
		if (!ret)
			ret = ec_read(EC_FAN_LO, &lo);
		if (!ret)
			ret = ec_read(EC_FAN_HI, &again);
		if (ret)
			return ret;
		if (hi == again) {
			*val = hi << 8 | lo;
			return 0;
		}
	}
	return -EAGAIN;
}

static umode_t e5573_is_visible(const void *data, enum hwmon_sensor_types type,
				u32 attr, int channel)
{
	return 0444;
}

static int e5573_read(struct device *dev, enum hwmon_sensor_types type,
		      u32 attr, int channel, long *val)
{
	if (type == hwmon_fan && attr == hwmon_fan_input)
		return fan_get(val);
	return -EOPNOTSUPP;
}

static int e5573_read_string(struct device *dev, enum hwmon_sensor_types type,
			     u32 attr, int channel, const char **str)
{
	if (type != hwmon_fan || attr != hwmon_fan_label)
		return -EOPNOTSUPP;
	*str = "Fan";
	return 0;
}

static const struct hwmon_ops e5573_ops = {
	.is_visible = e5573_is_visible,
	.read = e5573_read,
	.read_string = e5573_read_string,
};

static const struct hwmon_channel_info * const e5573_info[] = {
	HWMON_CHANNEL_INFO(fan, HWMON_F_INPUT | HWMON_F_LABEL),
	NULL
};

static const struct hwmon_chip_info e5573_chip = {
	.ops = &e5573_ops,
	.info = e5573_info,
};

static const struct dmi_system_id e5573_dmi[] = {
	{
		.matches = {
			DMI_EXACT_MATCH(DMI_SYS_VENDOR, "Acer"),
			DMI_EXACT_MATCH(DMI_PRODUCT_NAME, "Aspire E5-573"),
			DMI_EXACT_MATCH(DMI_BOARD_NAME, "ZORO_BH"),
		},
	},
	{ }
};
MODULE_DEVICE_TABLE(dmi, e5573_dmi);

static int __init e5573_fan_init(void)
{
	struct device *hwmon;

	if (!dmi_check_system(e5573_dmi))
		return -ENODEV;

	pdev = platform_device_register_simple(DRV_NAME, PLATFORM_DEVID_NONE,
					       NULL, 0);
	if (IS_ERR(pdev))
		return PTR_ERR(pdev);

	hwmon = devm_hwmon_device_register_with_info(&pdev->dev, DRV_NAME, NULL,
						     &e5573_chip, NULL);
	if (IS_ERR(hwmon)) {
		platform_device_unregister(pdev);
		return PTR_ERR(hwmon);
	}
	return 0;
}

static void __exit e5573_fan_exit(void)
{
	platform_device_unregister(pdev);	/* also removes the hwmon device */
}

module_init(e5573_fan_init);
module_exit(e5573_fan_exit);

MODULE_DESCRIPTION("Acer Aspire E5-573 fan speed sensor (read-only)");
MODULE_LICENSE("GPL");
