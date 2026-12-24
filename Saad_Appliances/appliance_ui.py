"""Small shared helper for the appliances.

The drawing helpers that were here moved to ayoub/smart_ui, so that all
eleven windows use the same colors, buttons and pictures.
"""


def no_params(params):
    from protocol import DeviceError
    if params.strip():
        raise DeviceError("E_BAD_PARAM", "command takes no parameters")
