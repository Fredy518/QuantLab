"""
Tests for data_infra.connection module

Tests credential management, configuration loading, and URL parsing.
"""

import os
import pytest
from unittest.mock import patch, MagicMock

from data_infra.connection import (
    _load_db_config,
    _parse_db_url,
    _validate_config,
    _log_connection_info,
    ConnectionManager,
    DatabaseConnectionError,
)


class TestParseDbUrl:
    """Tests for _parse_db_url function"""
    
    def test_parse_full_postgresql_url(self):
        """Test parsing full PostgreSQL URL with all components"""
        url = "postgresql://postgres:mypass@localhost:5432/alphadb"
        config = _parse_db_url(url)
        
        assert config['host'] == 'localhost'
        assert config['port'] == 5432
        assert config['user'] == 'postgres'
        assert config['password'] == 'mypass'
        assert config['database'] == 'alphadb'
    
    def test_parse_postgresql_url_without_password(self):
        """Test parsing PostgreSQL URL without password"""
        url = "postgresql://postgres@localhost:5432/alphadb"
        config = _parse_db_url(url)
        
        assert config['host'] == 'localhost'
        assert config['port'] == 5432
        assert config['user'] == 'postgres'
        assert config['password'] is None
        assert config['database'] == 'alphadb'
    
    def test_parse_postgresql_url_default_port(self):
        """Test parsing PostgreSQL URL with default port"""
        url = "postgresql://postgres:mypass@localhost/alphadb"
        config = _parse_db_url(url)
        
        assert config['host'] == 'localhost'
        assert config['port'] == 5432  # Default port
        assert config['user'] == 'postgres'
        assert config['password'] == 'mypass'
        assert config['database'] == 'alphadb'
    
    def test_parse_postgresql_url_default_user(self):
        """Test parsing PostgreSQL URL with default user"""
        url = "postgresql://localhost/alphadb"
        config = _parse_db_url(url)
        
        assert config['host'] == 'localhost'
        assert config['port'] == 5432
        assert config['user'] == 'postgres'  # Default user
        assert config['password'] is None
        assert config['database'] == 'alphadb'
    
    def test_parse_postgres_alias_url(self):
        """Test parsing postgres:// alias (should be converted to postgresql://)"""
        url = "postgres://postgres:mypass@localhost:5432/alphadb"
        config = _parse_db_url(url)
        
        assert config['host'] == 'localhost'
        assert config['port'] == 5432
        assert config['user'] == 'postgres'
        assert config['password'] == 'mypass'
        assert config['database'] == 'alphadb'
    
    def test_parse_invalid_scheme(self):
        """Test parsing URL with invalid scheme"""
        url = "mysql://postgres:mypass@localhost:5432/alphadb"
        
        with pytest.raises(ValueError, match="Invalid database URL scheme"):
            _parse_db_url(url)
    
    def test_parse_malformed_url(self):
        """Test parsing malformed URL"""
        url = "not-a-valid-url"
        
        with pytest.raises(ValueError, match="Failed to parse ALPHADB_URL"):
            _parse_db_url(url)


class TestValidateConfig:
    """Tests for _validate_config function"""
    
    def test_validate_complete_config(self):
        """Test validation of complete config with password"""
        config = {
            'host': 'localhost',
            'port': 5432,
            'user': 'postgres',
            'password': 'mypass',
            'database': 'alphadb',
        }
        # Should not raise
        _validate_config(config)
    
    def test_validate_missing_host(self):
        """Test validation fails when host is missing"""
        config = {
            'port': 5432,
            'user': 'postgres',
            'password': 'mypass',
            'database': 'alphadb',
        }
        
        with pytest.raises(ValueError, match="Missing required database config fields"):
            _validate_config(config)
    
    def test_validate_missing_password_without_dev_mode(self):
        """Test validation fails when password is missing and dev mode is off"""
        config = {
            'host': 'localhost',
            'port': 5432,
            'user': 'postgres',
            'password': None,
            'database': 'alphadb',
        }
        
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValueError, match="Database password not set"):
                _validate_config(config)
    
    def test_validate_missing_password_with_dev_mode(self):
        """Test validation allows missing password in dev mode"""
        config = {
            'host': 'localhost',
            'port': 5432,
            'user': 'postgres',
            'password': None,
            'database': 'alphadb',
        }
        
        with patch.dict(os.environ, {'QUANTLAB_DEV_MODE': 'true'}):
            # Should not raise
            _validate_config(config)
    
    def test_validate_invalid_port_type(self):
        """Test validation fails when port is not integer"""
        config = {
            'host': 'localhost',
            'port': 'not-an-int',
            'user': 'postgres',
            'password': 'mypass',
            'database': 'alphadb',
        }
        
        with pytest.raises(ValueError, match="Invalid port"):
            _validate_config(config)


class TestLoadDbConfig:
    """Tests for _load_db_config function"""
    
    def test_load_config_from_alphadb_url(self):
        """Test loading config from ALPHADB_URL environment variable"""
        env = {
            'ALPHADB_URL': 'postgresql://postgres:mypass@localhost:5432/alphadb'
        }
        
        with patch.dict(os.environ, env, clear=True):
            config = _load_db_config()
            
            assert config['host'] == 'localhost'
            assert config['port'] == 5432
            assert config['user'] == 'postgres'
            assert config['password'] == 'mypass'
            assert config['database'] == 'alphadb'
    
    def test_load_config_from_separate_env_vars(self):
        """Test loading config from separate ALPHADB_* environment variables"""
        env = {
            'ALPHADB_HOST': 'db.example.com',
            'ALPHADB_PORT': '5433',
            'ALPHADB_USER': 'admin',
            'ALPHADB_PASSWORD': 'secret',
            'ALPHADB_DATABASE': 'mydb',
        }
        
        with patch.dict(os.environ, env, clear=True):
            config = _load_db_config()
            
            assert config['host'] == 'db.example.com'
            assert config['port'] == 5433
            assert config['user'] == 'admin'
            assert config['password'] == 'secret'
            assert config['database'] == 'mydb'
    
    def test_load_config_alphadb_url_takes_precedence(self):
        """Test that ALPHADB_URL takes precedence over separate variables"""
        env = {
            'ALPHADB_URL': 'postgresql://postgres:urlpass@localhost:5432/alphadb',
            'ALPHADB_HOST': 'other.example.com',
            'ALPHADB_PASSWORD': 'otherpass',
        }
        
        with patch.dict(os.environ, env, clear=True):
            config = _load_db_config()
            
            # Should use values from ALPHADB_URL, not separate vars
            assert config['host'] == 'localhost'
            assert config['password'] == 'urlpass'
    
    def test_load_config_invalid_port_in_env_var(self):
        """Test loading config with invalid port in environment variable"""
        env = {
            'ALPHADB_PORT': 'not-a-number',
        }
        
        with patch.dict(os.environ, env, clear=True):
            with pytest.raises(ValueError, match="Invalid ALPHADB_PORT"):
                _load_db_config()


class TestLogConnectionInfo:
    """Tests for _log_connection_info function"""
    
    def test_log_connection_info_masks_password(self, caplog):
        """Test that password is masked in logs"""
        config = {
            'host': 'localhost',
            'port': 5432,
            'user': 'postgres',
            'password': 'secret_password',
            'database': 'alphadb',
        }
        
        _log_connection_info(config)
        
        # Check that password is masked
        assert '***' in caplog.text
        assert 'secret_password' not in caplog.text
        assert 'localhost' in caplog.text
        assert 'alphadb' in caplog.text
    
    def test_log_connection_info_no_password(self, caplog):
        """Test logging when password is None"""
        config = {
            'host': 'localhost',
            'port': 5432,
            'user': 'postgres',
            'password': None,
            'database': 'alphadb',
        }
        
        _log_connection_info(config)
        
        # Should log without error
        assert 'localhost' in caplog.text
        assert 'alphadb' in caplog.text


class TestConnectionManagerIntegration:
    """Integration tests for ConnectionManager with environment variables"""
    
    def test_connection_manager_loads_from_env(self):
        """Test that ConnectionManager loads config from environment"""
        env = {
            'ALPHADB_URL': 'postgresql://postgres:testpass@localhost:5432/testdb'
        }
        
        with patch.dict(os.environ, env, clear=True):
            # Reset singleton
            ConnectionManager.reset()
            
            # Create new instance
            manager = ConnectionManager()
            
            assert manager.config['host'] == 'localhost'
            assert manager.config['user'] == 'postgres'
            assert manager.config['password'] == 'testpass'
            assert manager.config['database'] == 'testdb'
            
            # Cleanup
            ConnectionManager.reset()
    
    def test_connection_manager_explicit_config_overrides_env(self):
        """Test that explicit config overrides environment variables"""
        env = {
            'ALPHADB_URL': 'postgresql://postgres:envpass@localhost:5432/envdb'
        }
        
        explicit_config = {
            'password': 'explicit_pass',
            'database': 'explicit_db',
        }
        
        with patch.dict(os.environ, env, clear=True):
            # Reset singleton
            ConnectionManager.reset()
            
            # Create with explicit config
            manager = ConnectionManager(explicit_config)
            
            # Explicit config should override env
            assert manager.config['password'] == 'explicit_pass'
            assert manager.config['database'] == 'explicit_db'
            # But other values from env should remain
            assert manager.config['host'] == 'localhost'
            
            # Cleanup
            ConnectionManager.reset()
    
    def test_connection_manager_dev_mode_allows_no_password(self):
        """Test that dev mode allows missing password"""
        env = {
            'ALPHADB_HOST': 'localhost',
            'ALPHADB_USER': 'postgres',
            'QUANTLAB_DEV_MODE': 'true',
        }
        
        with patch.dict(os.environ, env, clear=True):
            # Reset singleton
            ConnectionManager.reset()
            
            # Should not raise even without password
            manager = ConnectionManager()
            assert manager.config['host'] == 'localhost'
            
            # Cleanup
            ConnectionManager.reset()
