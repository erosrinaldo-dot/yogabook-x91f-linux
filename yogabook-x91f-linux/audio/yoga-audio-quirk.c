// SPDX-License-Identifier: GPL-2.0-only
/*
 * Lenovo Yoga Book YB1-X91F: describe the audio hardware that the ACPI
 * tables only describe partially (RT5677 codec GPIOs, TS3A227E jack IC).
 * Based on the YB1-X91 work by Yauhen Kharuzhy (jekhor/yogabook-linux-kernel).
 * Must be loaded before snd-soc-rt5677 (see yoga-audio.conf).
 */
#include <linux/acpi.h>
#include <linux/device.h>
#include <linux/dmi.h>
#include <linux/gpio/consumer.h>
#include <linux/gpio/machine.h>
#include <linux/gpio/property.h>
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/property.h>

#define RT5677_DEV "i2c-10EC5677:00"

static const struct software_node yb_rt5677_gpiochip_node = {
	.name = "rt5677",	/* label of the gpiochip registered by the codec */
};

static const struct property_entry yb_rt5677_props[] = {
	PROPERTY_ENTRY_BOOL("realtek,lout1-differential"),
	PROPERTY_ENTRY_BOOL("realtek,lout2-differential"),
	PROPERTY_ENTRY_BOOL("realtek,lout3-differential"),
	PROPERTY_ENTRY_BOOL("realtek,in1-differential"),
	PROPERTY_ENTRY_BOOL("realtek,in2-differential"),
	PROPERTY_ENTRY_GPIO("speaker-enable2-gpios", &yb_rt5677_gpiochip_node, 2, GPIO_ACTIVE_HIGH),
	PROPERTY_ENTRY_GPIO("headphone-enable-gpios", &yb_rt5677_gpiochip_node, 4, GPIO_ACTIVE_HIGH),
	{ }
};

static const struct software_node yb_rt5677_node = {
	.properties = yb_rt5677_props,
};

/* GpioIo resources of the RTEK ACPI node: 0 = reset, 1 = LDO2, 2 = speaker amp */
static const struct acpi_gpio_params yb_reset = { 0, 0, true };
static const struct acpi_gpio_params yb_ldo2 = { 1, 0, false };
static const struct acpi_gpio_params yb_spk = { 2, 0, false };
static const struct acpi_gpio_mapping yb_rt5677_gpios[] = {
	{ "realtek,reset-gpios", &yb_reset, 1 },
	{ "realtek,pow-ldo2-gpios", &yb_ldo2, 1 },
	{ "speaker-enable-gpios", &yb_spk, 1 },
	{ }
};

static const struct property_entry yb_ts3a227e_props[] = {
	PROPERTY_ENTRY_U32("ti,micbias", 7),
	{ }
};

static const struct software_node yb_ts3a227e_node = {
	.properties = yb_ts3a227e_props,
};

static const struct dmi_system_id yb_dmi[] = {
	{ .matches = { DMI_MATCH(DMI_PRODUCT_NAME, "Lenovo YB1-X91") } },
	{ }
};

static struct device *codec_dev;
static struct acpi_device *codec_adev;
static struct i2c_client *ts3a227e;
static bool gpios_added, node_added, chip_node_registered;

static void yb_cleanup(void)
{
	i2c_unregister_device(ts3a227e);
	if (node_added)
		device_remove_software_node(codec_dev);
	if (gpios_added)
		acpi_dev_remove_driver_gpios(codec_adev);
	if (chip_node_registered)
		software_node_unregister(&yb_rt5677_gpiochip_node);
	put_device(codec_dev);
}

static int __init yb_audio_init(void)
{
	struct i2c_board_info info = { };
	struct i2c_client *codec;
	int irq, ret;

	if (!dmi_check_system(yb_dmi))
		return -ENODEV;

	codec_dev = bus_find_device_by_name(&i2c_bus_type, NULL, RT5677_DEV);
	if (!codec_dev) {
		pr_err("yoga-audio: %s not found\n", RT5677_DEV);
		return -ENODEV;
	}
	if (codec_dev->driver) {
		pr_err("yoga-audio: codec already bound, load me before snd-soc-rt5677\n");
		put_device(codec_dev);
		return -EBUSY;
	}
	codec_adev = ACPI_COMPANION(codec_dev);
	codec = to_i2c_client(codec_dev);

	ret = software_node_register(&yb_rt5677_gpiochip_node);
	if (ret) {
		pr_err("yoga-audio: cannot register rt5677 gpiochip node: %d\n", ret);
		goto err;
	}
	chip_node_registered = true;

	ret = acpi_dev_add_driver_gpios(codec_adev, yb_rt5677_gpios);
	if (ret) {
		pr_err("yoga-audio: cannot add GPIO mapping: %d\n", ret);
		goto err;
	}
	gpios_added = true;

	ret = device_add_software_node(codec_dev, &yb_rt5677_node);
	if (ret) {
		pr_err("yoga-audio: cannot add codec software node: %d\n", ret);
		goto err;
	}
	node_added = true;

	/* The TS3A227E is the 2nd I2C address and the 2nd GpioInt of RTEK */
	irq = acpi_dev_gpio_irq_get(codec_adev, 1);
	if (irq < 0) {
		ret = irq;
		pr_err("yoga-audio: cannot get TS3A227E IRQ: %d\n", ret);
		goto err;
	}
	strscpy(info.type, "ts3a227e", sizeof(info.type));
	info.addr = 0x3b;
	info.dev_name = "ts3a227e";
	info.irq = irq;
	info.swnode = &yb_ts3a227e_node;
	ts3a227e = i2c_new_client_device(codec->adapter, &info);
	if (IS_ERR(ts3a227e)) {
		ret = PTR_ERR(ts3a227e);
		ts3a227e = NULL;
		pr_err("yoga-audio: cannot create TS3A227E: %d\n", ret);
		goto err;
	}

	pr_info("yoga-audio: RT5677 GPIOs and TS3A227E (irq %d) set up\n", irq);
	return 0;
err:
	yb_cleanup();
	return ret;
}

static void __exit yb_audio_exit(void)
{
	yb_cleanup();
}

module_init(yb_audio_init);
module_exit(yb_audio_exit);
MODULE_DESCRIPTION("Lenovo Yoga Book YB1-X91 audio hardware description");
MODULE_LICENSE("GPL");
