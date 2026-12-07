"""ACME Invoice Intelligence. Presentation only; Workflow owns processing and payment."""
import os
from pathlib import Path
import streamlit as st
from acme.interface import (
    batch_summary, disposition_chart, evidence_coverage,     evidence_rows, evidence_state, execution_configuration, execution_metrics,
    explain, export_batch_csv, export_batch_json, export_csv, export_json, failure_explanation, format_cost, format_duration, format_usd,
    inventory_note, inventory_rows, invoice_summary, ledger_payments, load_config, payment_presentation,
    process_uploads, processing_order, role_view, short_identifier, stages, status_label,
)

st.set_page_config(page_title='ACME Invoice Intelligence', layout='wide')

def _credential_present():
    return bool(os.environ.get('XAI_API_KEY'))

def _status_note(status):
    if status=='paid_mock': st.success('Simulated payment recorded. No bank transfer was made.')
    elif status=='rejected': st.error('Rejected. The workflow completed this decision, and no payment was created.')
    elif status=='held': st.warning('Held for review. No payment was created.')
    elif status=='duplicate': st.info('Duplicate receipt. The new simulated payment amount is $0.00.')
    else: st.write(status_label(status))

def _render_batch(results, runtime_dir):
    ledger=ledger_payments(runtime_dir)
    summary=batch_summary(results, ledger)
    batch=summary['batch']
    book=summary['ledger']
    st.subheader('This batch')
    st.caption('These figures describe only the invoices in the current Process Invoices action.')
    columns=st.columns(4)
    columns[0].metric('Invoices processed', batch['processed'], border=True)
    columns[1].metric('New simulated payments', batch['new_simulated_payment_count'], border=True)
    columns[2].metric('Rejected', batch['rejected'], border=True)
    columns[3].metric('Held', batch['held'], border=True)
    more=st.columns(4)
    more[0].metric('Duplicates', batch['duplicate'], border=True)
    more[1].metric('New simulated payment amount', format_usd(batch['new_simulated_payment_amount']), border=True)
    more[2].metric('Average processing time', format_duration(batch['average_application_ms']), border=True)
    more[3].metric('Total processing time', format_duration(batch['total_application_ms']), border=True)
    st.caption('The new payment amount includes only invoices whose disposition is a new simulated payment. Rejected, held, and duplicate invoice amounts are not added and are not savings.')
    chart=disposition_chart(batch)
    if chart:
        st.bar_chart({row['disposition']:row['count'] for row in chart}, height=220)
    else:
        st.info('No invoices in this batch.')
    provider=_provider_line(batch)
    st.write(provider)
    st.subheader('Persistent ledger')
    st.caption(book['label'])
    if not book['available']:
        st.write('Ledger unavailable.')
    else:
        led=st.columns(2)
        led[0].metric('Ledger payments', book['payment_count'], border=True)
        led[1].metric('Ledger amount', format_usd(book['payment_amount']), border=True)
        if ledger['payments']:
            st.dataframe(
                [{'Invoice':row['invoice_id'],'Amount':format_usd(row['amount']),'Receipt':row['payment_id']} for row in ledger['payments']],
                use_container_width=True, hide_index=True,
                column_config={'Receipt':st.column_config.TextColumn(width='large')},
            )
    table=[]
    for result in results:
        row=invoice_summary(result)
        table.append({
            'File':row['file'] or 'unavailable',
            'Invoice':row['invoice_id'] or 'unavailable',
            'Vendor':row['vendor'] or 'unavailable',
            'Amount':row['amount_display'],
            'Disposition':row['status_label'],
            'Status':row['status'] or 'unavailable',
            'Mode':row['mode_label'],
            'Reasons':', '.join(row['reason_codes']) or 'none',
        })
    st.dataframe(
        table, use_container_width=True, hide_index=True,
        column_config={
            'File':st.column_config.TextColumn(width='medium'),
            'Invoice':st.column_config.TextColumn(width='medium'),
            'Reasons':st.column_config.TextColumn(width='large'),
        },
    )
    labels=[f"{invoice_summary(result)['file']} — {status_label(result.get('status'))}" for result in results]
    selected=st.selectbox('Invoice detail', range(len(results)), format_func=lambda index: labels[index])
    _render_invoice(results[selected], ledger)
    st.subheader('Export')
    left, right=st.columns(2)
    left.download_button('Download JSON', export_json(results), file_name='invoice-results.json', mime='application/json')
    right.download_button('Download CSV', export_csv(results), file_name='invoice-results.csv', mime='text/csv')
    left.download_button('Download batch summary JSON', export_batch_json(results, ledger), file_name='batch-summary.json', mime='application/json')
    right.download_button('Download batch summary CSV', export_batch_csv(results, ledger), file_name='batch-summary.csv', mime='text/csv')

def _provider_line(batch):
    label={'partial':'Recorded partial total','complete':'Recorded complete total'}.get(batch.get('provider_measurement'), 'Unavailable')
    if batch['provider_responses'] is None:
        return 'Provider measurement: Unavailable. No provider usage was recorded. Missing usage is not zero.'
    cost='Unavailable' if batch['api_cost_usd'] is None else f"${batch['api_cost_usd']}"
    tokens='Unavailable' if batch['total_tokens'] is None else batch['total_tokens']
    note=' Attempts without recorded usage are omitted and are not counted as zero.' if batch.get('provider_measurement')=='partial' else ''
    return f"Provider measurement: {label}. Responses: {batch['provider_responses']}. Latency: {format_duration(batch['provider_latency_ms'])}. Tokens: {tokens}. Cost: {cost}.{note}"

def _render_invoice(result, ledger):
    summary=invoice_summary(result)
    pay=payment_presentation(result, ledger)
    st.warning('All payments are simulated. This screen does not send a payment to a bank.')
    if summary['mode']=='offline_mock':
        st.write(f"Execution mode: {summary['mode_label']} (`{summary['mode']}`). This is an offline simulation, not a provider response.")
    else:
        st.write(f"Execution mode: {summary['mode_label']} (`{summary['mode']}`).")
    _status_note(summary['status'])
    overview, evidence, inventory, agents, metrics, payment=st.tabs(['Overview','Evidence','Inventory','Agent Decisions','Execution Metrics','Payment or Exception'])
    with overview:
        st.write(f"**Disposition:** {summary['status_label']} (`{summary['status']}`)")
        facts=[
            {'Field':'Invoice','Value':summary['invoice_id'] or 'unavailable'},
            {'Field':'Vendor','Value':summary['vendor'] or 'unavailable'},
            {'Field':'Amount','Value':summary['amount_display']},
            {'Field':'Due date','Value':summary['due_date'] or 'unavailable'},
            {'Field':'Source','Value':short_identifier(summary['source_id'])},
        ]
        st.dataframe(facts, use_container_width=True, hide_index=True)
        with st.expander('Full source identifier'):
            st.code(summary['source_id'] or 'unavailable')
        if summary['items']:
            st.dataframe(summary['items'], use_container_width=True, hide_index=True)
        else:
            st.write('Line items: unavailable.')
        if summary['reasons']:
            st.dataframe([{'Code':item['code'],'Explanation':item['explanation']} for item in summary['reasons']], use_container_width=True, hide_index=True, column_config={'Explanation':st.column_config.TextColumn(width='large')})
        else:
            st.write('Reason codes: none.')
        policy=summary.get('policy') or {}
        if policy:
            st.write(f"Application policy: {policy.get('decision') or 'unavailable'} / {policy.get('reason') or 'unavailable'}.")
        if summary['error']:
            st.write(summary['error'])
        if result.get('provider_failure') or str(summary.get('error') or '').startswith('model request failed'):
            st.write(failure_explanation(result.get('provider_failure')))
    with evidence:
        partial=result.get('partial_validation') or {}
        if result.get('validation')=='partial':
            st.warning('Partial evidence. Only fields supported by the source are shown. Missing values were not filled in.')
            if partial.get('unresolved_fields'):
                st.dataframe(partial['unresolved_fields'], use_container_width=True, hide_index=True)
            if partial.get('lines'):
                st.dataframe([{'Item':line.get('item'),'Quantity':line.get('quantity'),'Anchor':line.get('item_anchor'),'Quotation':line.get('item_quote')} for line in partial['lines']], use_container_width=True, hide_index=True)
            else:
                st.write('No supported item and quantity line was recorded.')
        else:
            rows=evidence_rows(result)
            coverage=evidence_coverage(rows)
            if rows:
                st.write(f"Verified field instances: {coverage['verified']} of {coverage['total']}. Unsupported: {coverage['unsupported']}. Missing: {coverage['missing']}.")
                st.caption('Coverage counts the field instances in this workflow record, including each line item. A field is verified only when the workflow recorded that status.')
                visible=[{'Field':row['field'],'Value':row['value'] if row['value'] is not None else 'unavailable','State':evidence_state(row['status']),'Anchor':row['anchor'] or 'unavailable','Quotation':row['quote'] or 'unavailable'} for row in rows]
                st.dataframe(visible, use_container_width=True, hide_index=True, column_config={'Quotation':st.column_config.TextColumn(width='large'),'Anchor':st.column_config.TextColumn(width='medium')})
                with st.expander('Full evidence source identifier'):
                    st.code(rows[0]['source_id'] or 'unavailable')
            else:
                st.write('Evidence was not recorded for this invoice.')
    with inventory:
        if result.get('validation')=='partial':
            st.warning('Partial inventory validation. These findings do not complete the invoice and do not authorize a payment.')
        rows=inventory_rows(result)
        if rows:
            for row in rows:
                st.write(f"**{row['item'] or 'unavailable'}.** {inventory_note(row)}")
                values=st.columns(4)
                values[0].metric('Requested', 'unavailable' if row['requested'] is None else row['requested'])
                values[1].metric('Available', 'unavailable' if row['available'] is None else row['available'])
                values[2].metric('Difference', 'unavailable' if row['difference'] is None else f"{row['difference']:+d}")
                values[3].metric('Validation', row['validation'])
                if isinstance(row['requested'], int) and isinstance(row['available'], int):
                    st.bar_chart({'Requested':row['requested'],'Available':row['available']}, height=180)
            with st.expander('Inventory source and tool identifier'):
                st.dataframe([{'Item':row['item'],'Source':row['source'] or 'unavailable','Tool call':row['call_id'] or 'unavailable'} for row in rows], use_container_width=True, hide_index=True, column_config={'Source':st.column_config.TextColumn(width='large'),'Tool call':st.column_config.TextColumn(width='large')})
        else:
            st.write('Inventory lookup: not executed.')
    with agents:
        roles=role_view(result)
        current_stages={row['stage']:row for row in stages(result)}
        _role_summary('Approval agent', roles['approval'], ('decision','reason_code','amount_claim','stock_claims','evidence_ids','rule_refs','risks','unresolved'), current_stages['Approval decision'])
        _role_summary('Verification agent', roles['critique'], ('accepted','disposition','issue_code','discrepancies','unresolved','evidence_ids','rule_refs'), current_stages['Verification decision'])
        st.markdown('**Workflow stages**')
        st.caption('A stage is Not reached, Attempted, Completed, Failed, or Skipped. A completed rejection is a business decision. An attempted model call is not a completed decision.')
        st.dataframe(stages(result), use_container_width=True, hide_index=True, column_config={'detail':st.column_config.TextColumn(width='large')})
    with metrics:
        current=execution_metrics(result)
        rows=[
            {'Metric':'Model calls','Value':_shown(current['model_calls'])},
            {'Metric':'Provider responses','Value':_shown(current['provider_responses'])},
            {'Metric':'Provider latency','Value':format_duration(current['provider_latency_ms'])},
            {'Metric':'Application processing time','Value':format_duration(current['application_ms'])},
            {'Metric':'Tokens','Value':_shown(current['total_tokens'])},
            {'Metric':'API cost','Value':format_cost(current['cost_ticks'])},
            {'Metric':'Provider measurement','Value':{'partial':'Recorded partial total','complete':'Recorded complete total'}.get(current['provider_measurement'], 'Unavailable')},
            {'Metric':'Correction count','Value':_shown(current['correction_count'])},
            {'Metric':'Run id','Value':current['run_id'] or 'unavailable'},
            {'Metric':'Source id','Value':short_identifier(current['source_id'])},
        ]
        st.dataframe(rows, use_container_width=True, hide_index=True, column_config={'Value':st.column_config.TextColumn(width='large')})
        st.caption('Provider latency sums recorded provider responses. Application processing time is the local end-to-end measurement. Recorded cost uses provider-reported ticks divided by 10,000,000,000 and does not fill in missing attempts.')
        if current['provider_responses'] is None:
            st.write('Provider measurements: Unavailable. No provider usage was recorded. Missing usage is not zero.')
        elif current['provider_measurement']=='partial':
            st.write('Provider measurement: recorded partial total. Model calls without usage are omitted and are not zero.')
        with st.expander('Full execution identifiers'):
            st.code(f"run {current['run_id'] or 'unavailable'}\nsource {current['source_id'] or 'unavailable'}")
    with payment:
        st.write(pay['notice'])
        st.write(f"Invoice amount: {pay['invoice_amount_display']}. Newly paid in this result: {pay['newly_paid_display']}.")
        if summary['status']=='paid_mock':
            st.write(f"Simulated payment status: {pay['payment_status']}. Receipt: {pay['payment_id']}.")
            st.write('Ledger confirms this receipt.' if pay['ledger_confirms_receipt'] else 'This receipt was not found in the current ledger.')
        elif summary['status']=='duplicate':
            st.write(f"Existing simulated receipt: {pay['payment_id']}. The obligation was already paid, so the newly paid amount is {pay['newly_paid_display']}.")
            st.write('Ledger confirms the existing receipt.' if pay['ledger_confirms_receipt'] else 'The existing receipt was not found in the current ledger.')
        else:
            st.write('No payment was generated.')
            for code in summary['reason_codes']:
                st.write(f"{code}: {explain(code)}")
            st.write('The invoice amount is not a realized saving.')
        with st.expander('Pre-payment identity snapshot'):
            st.caption(pay['identity_note'])
            st.json(pay['identity_snapshot'] or {'identity':'unavailable'})

def _shown(value):
    return 'Unavailable' if value is None else value

def _role_summary(title, payload, keys, stage):
    st.markdown(f'**{title}**')
    st.write(stage['progress_label'])
    if stage.get('detail'):
        st.write(stage['detail'])
    if payload is None:
        return
    decision=payload.get('decision') or payload.get('disposition') or 'unavailable'
    reason=payload.get('reason_code') or payload.get('issue_code') or 'unavailable'
    st.write(f"Decision: {decision}. Reason: {reason}.")
    if 'accepted' in payload:
        st.write(f"Accepted: {payload.get('accepted')}. Discrepancies: {payload.get('discrepancies') or 'none'}. Unresolved: {payload.get('unresolved')}.")
    if payload.get('amount_claim') is not None:
        st.write(f"Amount claim: {payload.get('amount_claim')}.")
    if payload.get('stock_claims'):
        st.dataframe(payload['stock_claims'], use_container_width=True, hide_index=True)
    references=payload.get('evidence_ids') or []
    rules=payload.get('rule_refs') or []
    st.write(f"Evidence references: {len(references)}. Policy references: {len(rules) or 'none'}.")
    with st.expander(f'{title} structured record'):
        st.json({key:payload.get(key) for key in keys})

st.title('ACME Invoice Intelligence')
st.caption('Local invoice review for the Acme assessment prototype. All payments are simulated.')
selection=st.sidebar.radio('Execution mode', ['Offline Demonstration','Grok Live'], index=0, key='execution_mode')
st.sidebar.caption('Offline Demonstration is the default. Grok Live uses the configured Grok adapter and does not fall back to offline.')
acknowledged=st.sidebar.checkbox('I acknowledge that Grok Live sends the selected invoice content to the configured model provider.', value=False, key='live_ack')
config_path=st.sidebar.text_input('Config file', 'config.example.json', key='config_path')
runtime_dir=st.sidebar.text_input('Runtime directory', '', key='runtime_dir', help='Leave blank to use runtime_dir from the config file.')
st.sidebar.write('Provider credential configured.' if _credential_present() else 'Provider credential not configured.')
st.sidebar.caption('The credential value is read from the environment only when Grok Live runs. It is not shown or saved in results.')
try:
    loaded_cfg=load_config(config_path, runtime_dir or None)
except Exception:
    loaded_cfg=None
st.sidebar.subheader('Effective configuration')
if loaded_cfg is None:
    st.sidebar.write('Configuration could not be loaded.')
else:
    for row in execution_configuration(loaded_cfg, selection, _credential_present()):
        st.sidebar.write(f"{row['label']}: {row['value']}")
uploads=st.file_uploader('Invoice files', accept_multiple_files=True, key='uploads', help='Supported processing formats are TXT, CSV, XML, JSON, and PDF. Other files are held by the existing ingestion check.')
st.write('Offline Demonstration' if selection=='Offline Demonstration' else 'Grok Live')
if uploads:
    order=processing_order([item.name for item in uploads])
    st.subheader('Processing order')
    st.caption('One Process Invoices action uses this filename order, one shared workflow, and one ledger. A filename does not decide which documents are the same obligation.')
    st.dataframe([{'Step':index,'File':name} for index,name in enumerate(order, start=1)], use_container_width=True, hide_index=True)
    st.write(f'{len(uploads)} file{"s" if len(uploads)!=1 else ""} ready. Processing starts when you choose Process Invoices.')
else:
    st.write('No invoices uploaded.')
if st.button('Process Invoices', key='process'):
    if not uploads:
        st.error('Choose at least one invoice before processing.')
    elif selection=='Grok Live' and not acknowledged:
        st.error('Grok Live stays idle until the data-sharing acknowledgment is selected. Offline mode was not substituted.')
    else:
        try:
            cfg=load_config(config_path, runtime_dir or None)
        except Exception as exc:
            st.session_state['batch']=None
            st.error(f'Config could not be loaded: {type(exc).__name__}')
        else:
            payload=[(item.name, item.getvalue()) for item in uploads]
            st.session_state['batch']=process_uploads(payload, cfg, selection)
            st.session_state['batch_runtime']=str(Path(cfg.runtime_dir))
batch=st.session_state.get('batch')
if batch:
    _render_batch(batch, st.session_state.get('batch_runtime') or runtime_dir or load_config(config_path).runtime_dir)
else:
    st.info('Process Invoices to see the batch dashboard. Uploading a file does not run the workflow.')
