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

0. If possible, avoid using Windows for development. Linux, MacOS, or Windows Subsystem for Linux are all much more stable than standard Windows
   * Windows has made it very easy to use Ubuntu through windows through the [Microsoft store](https://www.microsoft.com/en-us/p/ubuntu/9nblggh4msv6?activetab=pivot:overviewtab)
   * If Windows is your only option, it should still work fine, but may cause additional issues to resolve when installing 
1. Install python >= 3.8 from https://www.python.org/downloads/
   * Check "Add Path to Environment Variables" when installing
   * Ensure it is installed correctly with ``which python`` or ``where python`` which should print the path to your installation directory
   * Double check version is also correction with ``python -V``
2. Clone package to your local system: ``git clone https://gitlab.com/sif_quant_team/sif_project.git``
3. Run `make install-develop` for a development environment or just `make install` for a base environment
   * If using windows, or `make` fails, set up the environment using the following instructions:
     * Install poetry: ``pip install poetry`` or follow instructions [here](https://python-poetry.org/docs/#installation)
        * If `python2.x` is installed elsewhere on your system you may have to use `pip3` 
     * Change directory to repository folder: ``cd sif_project``
     * Run `poetry install` for the development environment or `poetry install --no-dev` for the base environment
        * This step may take a while to resolve (use `-vvv` flag to debug if you think it stopped)
     * Run `poetry run pre-commit install` if you are creating a development environment

### Common Issues
If you're installing on Windows, make sure that you have Microsoft VS Build Tools 14.00 or above. This can be easily installed from Microsoft's website, and it required a restart after installation. After the install if you're still having issues with `bottleneck`, run `poetry run pip install bottleneck`.

If you run into any errors or are confused along the way, please contact another member for assistance. There are 
multiple small issues that may come up, but we have found easy solutions to the most common ones.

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