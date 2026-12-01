import argparse

def main():
    parser = argparse.ArgumentParser(description="Бэктест торговых стратегий на истории акций")
    parser.add_argument("--compare", action="store_true",
                        help="прогнать все стратегии по всем акциям и сохранить results.csv")
    if parser.parse_args().compare:
        import pandas as pd

        import backtest
        import data
        import strategies
        errors = []
        table = backtest.compare(data.TICKERS, list(strategies.STRATEGIES), on_error=errors.append)
        for e in errors:
            print(e)
        if table.empty:
            print("Нет данных ни по одной акции")
            return
        with pd.option_context("display.width", 200, "display.max_columns", 20):
            print(table.to_string(index=False))
        if not any(e.startswith("results.csv") for e in errors):
            print("\nСохранено в results.csv")
    else:
        import gui
        gui.run()

if __name__ == "__main__":
    main()
