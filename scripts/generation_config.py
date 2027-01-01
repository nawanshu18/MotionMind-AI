from dataclasses import dataclass


@dataclass
class GenerationConfig:
    prompt: str
    negative_prompt: str = ""
    width: int = 1280
    height: int = 704
    duration: int = 5
    fps: int = 24
    steps: int = 20
    cfg: float = 5.0
    seed: int | None = None

    def validate(self):
        if not self.prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        if self.width <= 0 or self.height <= 0:
            raise ValueError("Invalid resolution.")

        if self.duration <= 0 or self.fps <= 0:
            raise ValueError("Invalid duration or FPS.")

        if self.steps <= 0:
            raise ValueError("Steps must be positive.")

        return True


if __name__ == "__main__":
    config = GenerationConfig(
        prompt="A cinematic sports car driving through a futuristic city."
    )

    config.validate()

    print("Generation configuration validated.")
    print(config)