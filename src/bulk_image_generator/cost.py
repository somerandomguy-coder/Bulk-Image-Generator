IMAGE_OUTPUT_PRICE_USD = 0.039


def estimate_output_cost(total_images: int) -> float:
    return round(max(0, int(total_images)) * IMAGE_OUTPUT_PRICE_USD, 4)
