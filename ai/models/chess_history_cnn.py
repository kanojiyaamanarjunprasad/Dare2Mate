import torch
import torch.nn as nn


class ResidualBlock(nn.Module):
    """
    Two-convolution residual block.
    """

    def __init__(self, channels):

        super().__init__()

        self.conv1 = nn.Conv2d(
            channels,
            channels,
            kernel_size=3,
            padding=1,
            bias=False
        )

        self.bn1 = nn.BatchNorm2d(channels)

        self.relu = nn.ReLU(inplace=True)

        self.conv2 = nn.Conv2d(
            channels,
            channels,
            kernel_size=3,
            padding=1,
            bias=False
        )

        self.bn2 = nn.BatchNorm2d(channels)

    def forward(self, x):

        identity = x

        out = self.conv1(x)
        out = self.bn1(out)
        out = self.relu(out)

        out = self.conv2(out)
        out = self.bn2(out)

        out = out + identity
        out = self.relu(out)

        return out


class Dare2MateHistoryCNN(nn.Module):
    """
    History-aware Dare2Mate CNN.

    Input:
        26 channels
        18 original chessboard planes
        8 history planes

    Output:
        1776 move classes
    """

    def __init__(
        self,
        input_channels=26,
        cnn_channels=32,
        hidden_features=256,
        number_of_residual_blocks=3,
        dropout_rate=0.3,
        num_move_classes=1776
    ):

        super().__init__()

        self.input_channels = input_channels
        self.cnn_channels = cnn_channels
        self.hidden_features = hidden_features

        self.number_of_residual_blocks = (
            number_of_residual_blocks
        )

        self.dropout_rate = dropout_rate
        self.num_move_classes = num_move_classes

        # Initial convolution.
        self.stem = nn.Sequential(

            nn.Conv2d(
                input_channels,
                cnn_channels,
                kernel_size=3,
                padding=1,
                bias=False
            ),

            nn.BatchNorm2d(cnn_channels),

            nn.ReLU(inplace=True)

        )

        # Residual blocks.
        self.residual_blocks = nn.Sequential(

            *[
                ResidualBlock(cnn_channels)

                for _ in range(number_of_residual_blocks)
            ]

        )

        # Move prediction classifier.
        self.classifier = nn.Sequential(

            nn.Flatten(),

            nn.Linear(
                cnn_channels * 8 * 8,
                hidden_features
            ),

            nn.ReLU(inplace=True),

            nn.Dropout(dropout_rate),

            nn.Linear(
                hidden_features,
                num_move_classes
            )

        )

    def forward(self, x):

        if x.ndim != 4:

            raise ValueError(
                "Input must have shape "
                "(batch_size, 26, 8, 8)."
            )

        if x.shape[1:] != (
            self.input_channels,
            8,
            8
        ):

            raise ValueError(
                f"Expected input shape "
                f"(batch, {self.input_channels}, 8, 8), "
                f"received {tuple(x.shape)}."
            )

        x = self.stem(x)

        x = self.residual_blocks(x)

        x = self.classifier(x)

        return x


def create_history_model(
    device=None,
    num_move_classes=1776
):

    model = Dare2MateHistoryCNN(

        input_channels=26,

        cnn_channels=32,

        hidden_features=256,

        number_of_residual_blocks=3,

        dropout_rate=0.3,

        num_move_classes=num_move_classes

    )

    if device is not None:

        model = model.to(device)

    return model