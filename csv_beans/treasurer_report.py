# treasurer_report.py

import logging
from collections import defaultdict
from itertools import groupby
from operator import attrgetter

from csv_app.action import ActionFailed
from .database import *
from csv_app.report import *


logger = logging.getLogger('csv-beans.treasurer_report')


def grouped_accounts(accounts):
    r'''accounts reordered so each section, category-within-section and type-within-category is
    contiguous (itertools.groupby needs that), in order of first appearance.  Accounts keeps insertion
    order (sort_on_save=False), so an account added later via the TUI lands at the end of the table.
    '''
    accounts = list(accounts)
    levels = ("section", "category", "type")
    first_seen = {}
    for row in accounts:
        for i in range(1, len(levels) + 1):
            first_seen.setdefault(tuple(getattr(row, a) for a in levels[:i]), len(first_seen))
    return sorted(accounts,     # stable: accounts within a type keep their order
                  key=lambda row: tuple(first_seen[tuple(getattr(row, a) for a in levels[:i])]
                                        for i in range(1, len(levels) + 1)))


def _generate_report_data(cur_month, pdf=True, do_prints=False):
    r'''Shared logic to generate treasurer report data.

    Returns: (report, prev_balance, final_balance, prev_month_str, as_of)
    '''
    end_date = cur_month.end_date

    def find_final(end_date):
        r'''Find the final balance in the Reconcile table for end_date.

        Returns index, recon row.
        '''
        index = Reconcile.last_date(end_date)   # index just past end_date
        index -= 1
        error_msg = f"{end_date.strftime('%b %d, %y')}, month end final balance not found in Reconcile"
        if index < 0:                           # nothing on/before end_date ([-1] would be the LAST row)
            raise ActionFailed(error_msg)
        recon = Reconcile[index]
        if recon.account == 'cash' and recon.detail == 'w/starts':
            return index, recon
        raise ActionFailed(error_msg)

    final_index, final_balance = find_final(end_date)

    as_of = f"as of {end_date.strftime(Date_format)}"

    if do_prints:
        print(as_of)
        print()
    else:
        logger.info(as_of)

    prev_end_date  = cur_month.start_date - timedelta(days=1)
    prev_index, prev_balance = find_final(prev_end_date)

    prev_month_str = f"{abbr_month(prev_end_date.month)} '{str(prev_end_date.year)[2:]}"

    # Create Row_templates from Accounts:
    accounts = {}
    sections = []
    picks = {}  # 'expense, bf', expense, revenue, bf, cash flow, balance, bank, cash
    for section, categories in groupby(grouped_accounts(Accounts.values()), key=attrgetter("section")):
        # "Cash Flow" and "Balance"
        if section is None:
            continue
        cats = []
        if section == "Balance":
            cat_kws = dict(force=True)
            cats.append(Row_template("l1", "Expected Balance", 
        prev_bal :=         Row_template("l2", "Previous Balance", text2_format=prev_month_str),
           eb_cf :=         Row_template("l2", "Cash Flow"),
                        ))
        else:
            cat_kws = dict()
        for category, types in groupby(categories, key=attrgetter("category")):
            # "Breakfast", "Other", "Current Balance"
            if section == "Balance":
                type_kws = dict(force=True)
            else:
                type_kws = dict()
            types_ = []         # list of Row_templates
            for type, account_rows in groupby(types, key=attrgetter("type")):
                accounts_ = []  # list of Row_templates
                if section != "Balance":
                    for account_row in account_rows:
                        account = account_row.account
                        if not account.startswith("revenue") and not account.startswith("expense"):
                            if account.endswith(" tickets"):
                                templ = Row_template("l3", account, text2_format="({})")
                            else:
                                templ = Row_template("l3", account)
                            accounts[account] = templ
                            accounts_.append(templ)
                if type == "Expenses":
                    templ = Row_template("l2", type, *accounts_, invert_parent=True, **type_kws)
                    if category == "Breakfast":
                        picks["expense, bf"] = templ
                    else:
                        picks["expense"] = templ
                else:
                    templ = Row_template("l2", type, *accounts_, **type_kws)
                    if category == "Other":
                        picks["revenue"] = templ
                types_.append(templ)
                if section == "Balance":
                    picks[type.lower()] = templ
                else:
                    type_kws['pad'] = 5
            if category == "Breakfast":
                templ = Row_template("l1", category, *types_, text2_format="({}) showed up", **cat_kws)
                picks["bf"] = templ
            else:
                templ = Row_template("l1", category, *types_, **cat_kws)
            cats.append(templ)
            cat_kws['pad'] = 5
        if section == "Balance":
            templ = Row_template("l0", section, *cats, hide_value=True, pad=5)
        else:
            templ = Row_template("l0", section, *cats, pad=5)
        sections.append(templ)
        picks[section.lower()] = templ

    picks["cash flow"].add_parent(eb_cf)
    prev_bal += prev_balance.total
    if final_balance is not None:
        picks["cash"] += final_balance.total
    if cur_month.tickets_claimed is not None:
        picks["bf"].inc_text2_value(cur_month.tickets_claimed)

    other_revenue = defaultdict(int)   # {account: total}
    other_expenses = defaultdict(int)  # {account: total}

    details = {}  # {account, detail: Row_template}
    for i in range(prev_index, final_index):  # loop from prev_index up to (but not including) final_index
        recon = Reconcile[i]
        if recon.account.startswith("revenue") or recon.account.startswith("expense"):
            key = recon.account, recon.detail
            if key not in details:
                templ = Row_template("l3", recon.detail)
                details[key] = templ
                picks[recon.account].add_child(templ)
            details[key] += recon.total
            accounts["donations"] += recon.donations
        elif recon.section == "Cash Flow":
            if recon.account.endswith(" tickets"):
                accounts[recon.account].inc_text2_value(recon.tickets_sold)
            accounts[recon.account] += recon.total
            if (recon.account, "start") in Starts:
                accounts[recon.account] -= Starts[recon.account, "start"].total
            if recon.category == "Breakfast":
                accounts["bf donations"] += recon.donations
            else:
                accounts["donations"] += recon.donations

    # Create the report
    set_canvas("T-Report")
    report = Report(title=(Centered(span=5, size="title", bold=True),),
                    l0=(Left(bold=True, span=4),           Right(text_format="{:.2f}")),
                    l1=(Left(indent=1, bold=True, span=3), Right(text_format="{:.2f}", skip=1)),
                    l2=(Left(indent=2, bold=True, span=2), Right(text_format="{:.2f}", skip=2)),
                    l3=(Left(indent=3),                    Right(text_format="{:.2f}", skip=3)),
                   )

    report.new_row("title", "Treasurer's Report")
    report.new_row("title", as_of, size=report.default_size)

    picks["cash flow"].insert(report)
    picks["balance"].insert(report)

    if pdf:
        width, height = report.draw_init()
        page_width, page_height = get_pagesize()
        width_copies = (page_width - 10) // (width + 10)
        height_copies = page_height // height
        info_line = f"{page_width=}, {width=}, {width_copies=}; {page_height=}, {height=}, {height_copies=}"
        if do_prints:
            print(info_line)
        else:
            logger.info(info_line)
       #report.draw(2, 0)
       #report.draw(2 + width + 12, 0)
        for y_offset in range(0, round(page_height) - round(height), round(height) + 28):
            for x_offset in range(2, round(page_width) - 3 - round(width), round(width) + 22):
                report.draw(x_offset, y_offset)
        canvas_showPage()
        canvas_save()
    else:
        report.print_init()
        report.print()


def treasurer_report(step, app):
    r'''Generates the treasurer's report as a PDF (like --pdf option) but without prints.
    '''
    cur_month = Months.last_month()

    _generate_report_data(cur_month)

    app.set_changed()
    return step.mark_run(app)


def run():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--month", "-m", type=int, help="default: the last month in Months")
    parser.add_argument("--year", "-y", type=int,
                        help="default: the last month's year, or the year before if --month is later")
    parser.add_argument("--pdf", "-p", action="store_true", default=False)

    args = parser.parse_args()

    load_database(exclusive=False)     # before Months.last_month() -- Months is empty until loaded
    last_month = Months.last_month()

    month = args.month if args.month is not None else last_month.month
    if args.year is None:
        year = last_month.year
        if month > last_month.month:   # e.g. --month 11 when the last month is Jan
            year -= 1
    else:
        year = args.year
        if year < 2000:
            year += 2000

    print()
    print("Current month", abbr_month(month), year)
    cur_month = Months[year, month]

    _generate_report_data(cur_month, pdf=args.pdf, do_prints=True)
