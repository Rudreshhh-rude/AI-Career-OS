import logging
import sys

def get_logger(name="AI-Career-OS"):
    logger = logging.getLogger(name)
    
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(logging.INFO)
        
        formatter = logging.Formatter('%(levelname)-5s %(message)s')
        handler.setFormatter(formatter)
        
        logger.addHandler(handler)
        
    return logger

logger = get_logger()
