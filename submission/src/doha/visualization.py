"""Six required figures drawn with pandas plotting and generated findings."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml

BASE_DIR = Path(__file__).resolve().parents[2]
with (BASE_DIR / 'config.yaml').open(encoding='utf-8') as file:
    config = yaml.safe_load(file)
INTERIM_DIR = BASE_DIR / config['paths']['interim']
REPORTS_DIR = BASE_DIR / config['paths']['reports']
FIGURES_DIR = BASE_DIR / config['paths']['figures']
FIGURES_DIR.mkdir(parents=True, exist_ok=True)
plt.style.use('ggplot')
plt.rcParams.update({'figure.dpi':120, 'savefig.dpi':200, 'font.size':10,
                     'axes.titlesize':13, 'figure.facecolor':'white', 'axes.facecolor':'#f8fafc'})
FIGURES = [
 ('Food Price Time Series', '01_food_price_time_series.png'),
 ('Unit Standardization Boxplots', '02_unit_standardization_boxplots.png'),
 ('Latest Month YoY Changes', '03_latest_month_yoy.png'),
 ('Missingness Before and After', '04_missingness_before_after.png'),
 ('Price Distribution Before and After', '05_price_distribution_before_after.png'),
 ('Merge Match Results', '06_merge_match_results.png')]

def save_figure(fig, filename):
    fig.tight_layout(rect=(0,0,1,0.95) if fig._suptitle else None)
    fig.savefig(FIGURES_DIR / filename, dpi=200, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print('Saved:', filename)

def load_data():
    return (pd.read_csv(INTERIM_DIR / 'fao_profiled.csv'),
            pd.read_csv(INTERIM_DIR / 'fao_cleaned.csv'),
            pd.read_csv(INTERIM_DIR / 'fao_text_processed.csv'),
            pd.read_csv(INTERIM_DIR / 'integrated_monthly_prices.csv'),
            pd.read_csv(REPORTS_DIR / 'merge_summary.csv'))

def plot_time_series(monthly):
    commodities = ['Wheat (flour)', 'Rice (packaged)', 'Rice (unpackaged)']
    data = monthly.loc[monthly['commodity'].isin(commodities) & monthly['price_type'].eq('RETAIL')
                       & monthly['geographic_level'].eq('national') & monthly['standard_unit'].eq('kg')].copy()
    data['date'] = pd.to_datetime(data['month'], format='%Y-%m', utc=True)
    dates = pd.date_range(config['date_range']['start'], config['date_range']['end'], freq='MS', tz='UTC')
    # Missing summarized months remain NaN and appear as gaps.
    prices = data.pivot(index='date', columns='commodity', values='median_price')
    prices = prices.reindex(index=dates, columns=sorted(commodities))
    fig, ax = plt.subplots(figsize=(13,6))
    prices.plot.line(ax=ax, linewidth=2, color=['#dc2626','#059669','#2563eb'])
    ax.set(title='Egypt National Retail Prices: Wheat Flour and Rice',
           xlabel='Month (UTC; monthly observations)', ylabel='Median price (EGP/kg)')
    ax.legend(title='Commodity')
    save_figure(fig, FIGURES[0][1])

def plot_unit_boxplots(processed):
    units = sorted(processed['standard_unit'].dropna().unique())
    fig, axes = plt.subplots(len(units),2,figsize=(16,4.5*len(units)),squeeze=False)
    for row, unit in enumerate(units):
        data = processed.loc[processed['standard_unit'].eq(unit)]
        before, after = {}, {}
        for commodity in sorted(data['commodity'].unique()):
            group = data.loc[data['commodity'].eq(commodity)]
            source_units = '/'.join(sorted(group['original_unit'].dropna().unique()))
            before[f'{commodity} [{source_units}]'] = pd.Series(group['original_price'].dropna().values)
            after[commodity] = pd.Series(group['standard_price'].dropna().values)
        specifications = [(0,before,f'Before standardization: {unit} group','Price (EGP/source unit in labels)','#93c5fd'),
                          (1,after,f'After standardization: {unit} group',f'Price (EGP/{unit})','#86efac')]
        for col, values, title, ylabel, color in specifications:
            ax = axes[row,col]
            pd.DataFrame(values).plot.box(ax=ax,patch_artist=True,
                boxprops={'facecolor':color},medianprops={'color':'#1e293b'},rot=40)
            ax.set(title=title,xlabel='Commodity',ylabel=ylabel)
        maximum = max(data['original_price'].max(),data['standard_price'].max())*1.1
        for ax in axes[row]:
            ax.set_ylim(0,maximum)
    converted = int(processed['conversion_factor'].ne(1).sum())
    fig.suptitle(f'Prices Before and After Unit Standardization | Numeric conversions: {converted}',fontsize=15)
    save_figure(fig,FIGURES[1][1])

def plot_latest_yoy(monthly):
    latest = monthly['month'].max()
    data = monthly.loc[monthly['month'].eq(latest) & monthly['price_type'].eq('RETAIL')
                       & monthly['geographic_level'].eq('national')].copy()
    missing = int(data['yoy_change_pct'].isna().sum())
    values = data.dropna(subset=['yoy_change_pct']).sort_values('yoy_change_pct')
    series = values.set_index('commodity')['yoy_change_pct']
    fig, ax = plt.subplots(figsize=(12,7))
    series.plot.barh(ax=ax,color=['#dc2626' if v>0 else '#059669' if v<0 else '#64748b' for v in series])
    for bars in ax.containers:
        ax.bar_label(bars,fmt='%.2f%%',padding=4,fontsize=9)
    ax.axvline(0,color='#1e293b',linewidth=1)
    ax.margins(x=0.20)
    ax.set(title=f'Egypt National Retail YoY Price Change | {latest} (monthly UTC label)',
           xlabel='Change from the same month a year earlier (%)',ylabel='Commodity')
    ax.text(0.99,0.01,f'Unavailable YoY values: {missing}',transform=ax.transAxes,ha='right',fontsize=9)
    save_figure(fig,FIGURES[2][1])

def plot_missingness(raw,cleaned):
    columns = sorted(['Date','iso3_country_code','series_name','price','source_file','source_row'])
    values = pd.DataFrame({'Before cleaning':raw[columns].isna().mean()*100,
                           'After cleaning':cleaned[columns].isna().mean()*100})
    fig, ax = plt.subplots(figsize=(12,6))
    values.plot.barh(ax=ax,color=['#dc2626','#059669'])
    for bars in ax.containers:
        ax.bar_label(bars,fmt='%.2f%%',padding=4,fontsize=9)
    ax.set(title='FAO Missing Values Before and After Cleaning',xlabel='Missing values (%)',ylabel='Column',xlim=(0,115))
    ax.invert_yaxis()
    save_figure(fig,FIGURES[3][1])
    values.rename(columns={'Before cleaning':'before_missing_pct','After cleaning':'after_missing_pct'}).rename_axis('column').reset_index().to_csv(REPORTS_DIR/'missingness_comparison.csv',index=False)

def plot_price_distribution(raw,processed):
    # One key numeric variable keeps both panels in the same physical unit.
    commodity = 'Wheat (flour)'
    data = processed.loc[processed['commodity'].eq(commodity) & processed['standard_unit'].eq('kg')]
    original = pd.to_numeric(raw.loc[raw['series_name'].isin(data['series_name'].unique()),'price'],errors='coerce').dropna()
    cleaned = data['standard_price'].dropna()
    combined = np.concatenate([original.values,cleaned.values])
    bins = np.histogram_bin_edges(combined[np.isfinite(combined)],bins=25)
    source_units = '/'.join(sorted(data['original_unit'].dropna().unique()))
    fig, axes = plt.subplots(1,2,figsize=(13,5))
    pd.Series(original.values,name='Price').plot.hist(ax=axes[0],bins=bins,color='#60a5fa',edgecolor='white')
    pd.Series(cleaned.values,name='Price').plot.hist(ax=axes[1],bins=bins,color='#34d399',edgecolor='white')
    axes[0].set(title='Before cleaning',xlabel=f'Original price (EGP/{source_units})',ylabel='Observations (count)')
    axes[1].set(title='After cleaning and standardization',xlabel='Standard price (EGP/kg)',ylabel='Observations (count)')
    upper = max(ax.get_ylim()[1] for ax in axes)
    for ax in axes:
        ax.set_xlim(bins[0],bins[-1])
        ax.set_ylim(0,upper)
    fig.suptitle(f'{commodity}: Price Distribution Before and After Cleaning',fontsize=15)
    save_figure(fig,FIGURES[4][1])

def plot_merge_matches(merge_summary):
    values = merge_summary.set_index('merge')[['matched','left_only','right_only']].sort_index()
    values = values.rename(columns={'matched':'Matched','left_only':'Left only','right_only':'Right only'})
    values.index = values.index.str.replace(' + ','\n+ ',regex=False)
    fig, ax = plt.subplots(figsize=(13,6))
    values.plot.bar(ax=ax,color=['#059669','#f59e0b','#2563eb'],rot=0)
    for bars in ax.containers:
        ax.bar_label(bars,padding=4,fontsize=9)
    ax.set(title='Integration Match Results: National Prices Stay National',xlabel='Merge',ylabel='Records by match category (count)')
    ax.set_ylim(0,values.to_numpy().max()*1.2)
    save_figure(fig,FIGURES[5][1])

def generate_report(raw,cleaned,processed,monthly,merge_summary):
    latest_month = monthly['month'].max()
    latest = monthly.loc[monthly['month'].eq(latest_month) & monthly['price_type'].eq('RETAIL')
                         & monthly['geographic_level'].eq('national')].dropna(subset=['yoy_change_pct'])
    food = monthly.loc[monthly['commodity'].isin(['Wheat (flour)','Rice (packaged)','Rice (unpackaged)'])
                        & monthly['price_type'].eq('RETAIL') & monthly['standard_unit'].eq('kg')]
    food_latest = food.loc[food['month'].eq(latest_month)].sort_values('commodity')
    prices = '; '.join(f'{r.commodity}: {r.median_price:.2f} EGP/kg' for r in food_latest.itertuples() if pd.notna(r.median_price))
    converted = int(processed['conversion_factor'].ne(1).sum())
    if latest.empty:
        yoy_note = f'No valid year-over-year comparisons are available for {latest_month}; missing comparison prices remain missing.'
    else:
        high, low = latest.loc[latest['yoy_change_pct'].idxmax()], latest.loc[latest['yoy_change_pct'].idxmin()]
        yoy_note = (f"In {latest_month}, {high['commodity']} had the highest available YoY change ({high['yoy_change_pct']:.2f}%), "
                    f"and {low['commodity']} the lowest ({low['yoy_change_pct']:.2f}%). Each comparison uses the same calendar month one year earlier.")
    wheat = processed.loc[processed['commodity'].eq('Wheat (flour)') & processed['standard_unit'].eq('kg')]
    raw_wheat = raw.loc[raw['series_name'].isin(wheat['series_name'].unique()),'price'].dropna()
    after_wheat = wheat['standard_price'].dropna()
    econ = merge_summary.loc[merge_summary['merge'].eq('FAO + World Bank')].iloc[0]
    wiki = merge_summary.loc[merge_summary['merge'].eq('FAO + Wikipedia Governorates')].iloc[0]
    notes = [
        f'Latest monthly medians ({latest_month}): {prices}. Missing months are plotted as gaps rather than interpolated prices.',
        f'{converted} observations require numeric unit conversion in these snapshots; standardized labels preserve separate kg, liter and unit groups. '
        + ('The before/after numeric distributions therefore coincide.' if converted==0 else 'Conversion factors are applied before comparisons within each unit group.'),
        yoy_note,
        f"Missing country codes fall from {int(raw['iso3_country_code'].isna().sum())} to {int(cleaned['iso3_country_code'].isna().sum())}, using confirmed Egypt provenance. "
        f"The {int(cleaned['price'].isna().sum())} missing prices ({cleaned['price'].isna().mean()*100:.2f}%) are preserved.",
        f'Wheat-flour distributions contain {len(raw_wheat)} available raw prices and {len(after_wheat)} standardized prices; '
        f'their medians are {raw_wheat.median():.2f} and {after_wheat.median():.2f} EGP/kg respectively. '
        f"Potential outliers are flagged and retained ({int(cleaned['is_outlier'].sum())} across the full dataset).",
        f"The World Bank join matches {int(econ['matched'])} monthly rows and leaves {int(econ['left_only'])} without an economic-year match. "
        f"Wikipedia matches {int(wiki['matched'])} price rows because all prices are national; its {int(wiki['right_only'])} governorates remain a separate reference table."]
    sections = ['# Data Visualization Notes\n\nProject: Egyptian Food Price Monitor\n\n'
                'All six figures use pandas plotting on pipeline-computed data. Monthly dates are UTC labels, not daily observation times.\n\n']
    for index, ((title,filename),note) in enumerate(zip(FIGURES,notes),start=1):
        sections.append(f'## Figure {index}: {title}\n\n![{title}](figures/{filename})\n\n{note}\n\n')
    sections.append('## Interpretation\n\nAnnual economic indicators are attached by year and are not monthly measurements. '
                    'National food-price series cannot estimate differences between governorates.\n')
    content = ''.join(sections)
    (REPORTS_DIR/'visualization_notes.md').write_text(content,encoding='utf-8')
    (REPORTS_DIR/'visualization_report.md').write_text(content.replace('# Data Visualization Notes','# Data Visualization Report',1),encoding='utf-8')
    print('Generated visualization_notes.md and visualization_report.md')

def main():
    raw,cleaned,processed,monthly,merge_summary = load_data()
    plot_time_series(monthly)
    plot_unit_boxplots(processed)
    plot_latest_yoy(monthly)
    plot_missingness(raw,cleaned)
    plot_price_distribution(raw,processed)
    plot_merge_matches(merge_summary)
    generate_report(raw,cleaned,processed,monthly,merge_summary)
    print('Visualization completed: 6 pandas figures and per-figure findings.')

if __name__ == '__main__':
    main()
