<div align="center">
  <img src="https://images.squarespace-cdn.com/content/v1/5eb2c11998fcbd048420afd6/1589248537438-3QW5BYIARLRUGDSUOOKU/ke17ZwdGBToddI8pDm48kJUlZr2Ql5GtSKWrQpjur5t7gQa3H78H3Y0txjaiv_0fDoOvxcdMmMKkDsyUqMSsMWxHk725yiiHCCLfrh8O1z5QPOohDIaIeljMHgDF5CVlOqpeNLcJ80NK65_fV7S1UYapt4KGntwbjD1IFBRUBU6SRwXJogFYPCjZ6mtBiWtU3WUfc_ZsVm9Mi1E6FasEnQ/SIF-Logo-Red-White-Outline-No-Border-thick.png?format=300w"><br>
</div>

-----------------

# sif: A quantitative finance toolkit for researching, deploying, and monitoring algorithmic trading strategies

## What is it?

**sif** is a Python package that provides a framework for researching systematic trading strategies. The package is 
designed at a high-level to allow end-users to easily port the entire system to their own development environment,
starting with the data intake, all the way to live trading. The core of the design consists of an OOP based system for 
building, backtesting, and tuning algorithmic trading strategies. The goal is to abstract away the implementation 
details of a backtesting system to allow the researcher to focus on building their **model**, aka **alpha strategy**. 
Additionally, **sif** provides many tools for further analysis as well as key functionality for bringing an alpha 
strategy to production (live trading).

## Main Features

**sif** is currently divided into 4 main subpackages:
* **tools** - Alpha platform framework with backtesters, operators for strategy design, and metrics for assessing performance
* **infrastructure** - Internal infrastructure, mostly smaller projects that are still in development, or connect to server for backend tools  
* **live trading** - Portfolio management, live trading api, and performance tracking/monitoring
* **insights** - Toolkit for applying machine learning methods to alpha strategy research

*please see individual package README for more details*

## Installation

### Prerequisites

* **Python 3.8 - 3.11** (Python 3.10 or 3.11 recommended for best compatibility)
* **Operating System**: Linux, macOS, or Windows Subsystem for Linux (WSL) recommended
  * Windows native is supported but may require additional setup
  * For Windows users: [Install Ubuntu via Microsoft Store](https://www.microsoft.com/en-us/p/ubuntu/9nblggh4msv6?activetab=pivot:overviewtab)

### Quick Start

1. **Install Python** (if not already installed)
   ```bash
   # Verify Python version (should be 3.8-3.11)
   python --version
   ```
   * Download from https://www.python.org/downloads/ if needed
   * On macOS/Linux, consider using `conda` or `pyenv` for version management

2. **Clone the repository**
   ```bash
   git clone git@github.com:sif-quant-team/sif.git
   cd sif
   ```

3. **Install the package**
   ```bash
   # For development (includes testing, documentation, and Jupyter tools)
   make install-develop

   # OR for production (minimal dependencies)
   make install
   ```

### Alternative Installation (without make)

If you're on Windows or `make` is not available:

```bash
# Development installation
pip install -r requirements-dev.txt
pip install -e .
pre-commit install

# OR production installation
pip install -r requirements.txt
pip install -e .
```

### Recommended: Use a Virtual Environment

Using `conda` (recommended for data science):
```bash
conda create -n sif python=3.11 -y
conda activate sif
cd sif
make install-develop
```

Using `venv`:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements-dev.txt
pip install -e .
```

### Verify Installation

Test that everything is working:
```bash
python -c "import sif; import pandas; import numpy; print('✓ SIF installed successfully!')"
```

### Common Issues

**Issue**: `bottleneck` installation fails on older Python versions
* **Solution**: Use Python 3.10 or 3.11, which have pre-built wheels for all dependencies

**Issue**: Installation works but imports fail
* **Solution**: Make sure you've activated your virtual environment before running code

**Issue**: Pre-commit hooks fail
* **Solution**: Run `isort sif/` and `flake8 sif/` to check for style issues

If you encounter any errors, please open an issue on GitHub or contact a team member for assistance.

## Background

The Smith Investment Fund (SIF) is a student-run investment organization at the University of Maryland founded in 2018.
The group is divided into two teams based on main investing disciplinaries: fundamental and quantitative. The 
quantitative team seeks to employ empirically based systems for researching algorthmic trading strategies. Since many
quantitative finance tools are proprietary or locked behind paywalls, SIF has a secondary goal of providing these tools 
for the general public so that we may advance the field of quantitative finance together. More information about the 
team can be found on the website: https://www.smithinvestmentfund.com/

## Documentation

The official documentation for the **sif** package can be found [here](docs/_build/html/index.html)

## Contributing to SIF

Since SIF is a student organization, by nature we have a cycle of contributors to the package, and are regularly 
onboarding new members. Because of this, it is imperative that the code we write is well written, extensively documented,
and regularly maintained. To help alleviate this burden, **sif** has established a CI/CD pipeline that helps 
automatically maintain documentation, code styling, and unit testing. Below are some guidelines and resouces you should 
consider before beginning to contribute to the project.

* [Google python style guide](https://google.github.io/styleguide/pyguide.html)
    * Emphasis on docstrings
* While we do not enforce [PyLint](https://www.pylint.org/) in our CI/CD pipeline, it is encouraged to utilize it in your own development to help clean up your code
    * [Black code formatter](https://black.readthedocs.io/en/stable/) can automatically fix many PyLint issues
* [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) is another practice that is not enforced, but can be helpful for organization purposes    
* CI/CD Enforcement - What is checked automatically (You should check these before creating a merge request)
    * [flake8](https://flake8.pycqa.org/en/latest/) with `--max-line-length=120`
        * A *lighter* PyLint
    * [isort](https://timothycrosley.github.io/isort/)
        * Cleans up import statements
    * [pytest](https://docs.pytest.org/en/stable/)
        * Runs unit tests to ensure nothing has been broken from recent changes
