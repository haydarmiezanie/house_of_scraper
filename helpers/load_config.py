from helpers.logger import setup_logger, log_exception

logger = setup_logger(__name__)
def load_config(filepath):
    """Loads configuration data from a file.

    This function supports loading configuration data from JSON and YAML files. It raises an error if the file format is unsupported or if there's an issue loading the file.

    Args:
        filepath: The path to the configuration file.

    Returns:
        A dictionary containing the configuration data.

    Raises:
        RuntimeError: If the configuration file cannot be loaded due to an unsupported format, invalid data, or file not found error.
    """
    # Import necessary libraries
    import os,yaml,json
    
    # Check if the file exists
    _, ext = os.path.splitext(filepath.lower())

    # Check if the file has a supported extension
    if ext not in ['.yaml', '.yml', '.json']:
        raise log_exception(logger.error, RuntimeError(
            "Unsupported file format. Only .json and .yaml/.yml are supported."
        ))

    try:
        # Load the file based on its extension
        with open(filepath, 'r', encoding='utf-8') as f:
            if ext in ['.yaml', '.yml']:
                return yaml.safe_load(f)
            return json.load(f)
    except (yaml.YAMLError, json.JSONDecodeError, ValueError, FileNotFoundError) as e:
        raise log_exception(logger.error, RuntimeError(f"Error loading config file: {e}")) from e