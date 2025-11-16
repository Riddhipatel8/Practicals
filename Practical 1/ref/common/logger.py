"""
Module for custom logging utilities.

This module provides a Logger class for managing logging with file and stream handlers.
"""

import logging
import os
import sys


class Logger:
    """
    A wrapper class for logging.Logger that provides unified interface for shared and named loggers.
    """

    def __init__(self, logger, use_root=True):
        """
        Initializes the custom Logger instance.

        Args:
            logger (logging.Logger): The logger instance to wrap.
            use_root (bool): If True, logging methods expect (name, message) so
            you can pass the logger name at call time.
        """
        self._logger = logger
        self._use_root = use_root

    @staticmethod
    def create_logger(name=None, log_file="app.log", log_dir="logs", stream_log=False, file_log=False, build_type="DEBUG"):
        """
        Creates and returns a logger with file and/or stream handlers.

        If name is None, configure a single shared (root) logger and return a wrapper
        whose methods accept (name, message) at call time.
        If name is provided, configure and return a wrapper around that named logger
        (backwards-compatible behavior).
        """
        if not stream_log and not file_log:
            raise ValueError("Either 'stream_log' or 'file_log' must be True.")

        try:
            if file_log and not os.path.exists(log_dir):
                os.makedirs(log_dir)

            build_type = build_type.upper()
            if build_type == "DEBUG":
                level = logging.DEBUG
            else:
                level = logging.WARNING

            # Decide once whether we're using the root logger
            use_root = name is None
            if use_root:
                logger = logging.getLogger()
            else:
                logger = logging.getLogger(name)
                # keep named loggers from propagating to root handlers to avoid duplicates
                logger.propagate = False

            logger.setLevel(level)

            # Clear existing handlers to avoid duplicate logs when reusing the same logger/root
            if logger.handlers:
                logger.handlers.clear()

            log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'

            if file_log:
                Logger.__add_file_handler(logger, log_file, log_dir, level, log_format)

            if stream_log:
                Logger.__add_stream_handler(logger, level, log_format)

            # return wrapper with unified _use_root
            return Logger(logger, use_root=use_root)

        except Exception as e:
            raise RuntimeError(f"Error creating logger: {e}") from e

    @staticmethod
    def __add_file_handler(logger, log_file, log_dir, level, log_format):
        """
        Adds a file handler to the logger.

        Args:
            logger (logging.Logger): The logger to add the handler to.
            log_file (str): The log file name.
            log_dir (str): The log directory.
            level (int): The logging level.
            log_format (str): The log format string.
        """
        log_path = os.path.join(log_dir, log_file)
        file_handler = logging.FileHandler(log_path, mode='a')
        file_handler.setLevel(level)
        file_formatter = logging.Formatter(log_format)
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)

    @staticmethod
    def __add_stream_handler(logger, level, log_format):
        """
        Adds a stream handler to the logger.

        Args:
            logger (logging.Logger): The logger to add the handler to.
            level (int): The logging level.
            log_format (str): The log format string.
        """
        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setLevel(level)
        stream_formatter = logging.Formatter(log_format)
        stream_handler.setFormatter(stream_formatter)
        logger.addHandler(stream_handler)

    # Methods accept (name, message) when _use_root=True,
    # or just (message) when wrapper was created for a specific named logger.
    def info(self, *args):
        """
        Logs an info message.

        Args:
            *args: If use_root is True, expects (name, message). Otherwise, expects (message).
        """
        if self._use_root:
            if len(args) != 2:
                raise ValueError("When logger is shared, call info(name, message).")
            name, message = args
            logging.getLogger(name).info(message)
        else:
            message = args[0] if args else ""
            self._logger.info(message)

    def debug(self, *args):
        """
        Logs a debug message.

        Args:
            *args: If use_root is True, expects (name, message). Otherwise, expects (message).
        """
        if self._use_root:
            if len(args) != 2:
                raise ValueError("When logger is shared, call debug(name, message).")
            name, message = args
            logging.getLogger(name).debug(message)
        else:
            message = args[0] if args else ""
            self._logger.debug(message)

    def warning(self, *args):
        """
        Logs a warning message.

        Args:
            *args: If use_root is True, expects (name, message). Otherwise, expects (message).
        """
        if self._use_root:
            if len(args) != 2:
                raise ValueError("When logger is shared, call warning(name, message).")
            name, message = args
            logging.getLogger(name).warning(message)
        else:
            message = args[0] if args else ""
            self._logger.warning(message)

    def error(self, *args):
        """
        Logs an error message.

        Args:
            *args: If use_root is True, expects (name, message). Otherwise, expects (message).
        """
        if self._use_root:
            if len(args) != 2:
                raise ValueError("When logger is shared, call error(name, message).")
            name, message = args
            logging.getLogger(name).error(message)
        else:
            message = args[0] if args else ""
            self._logger.error(message)