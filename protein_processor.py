#!/usr/bin/env python3
"""
Protein Data Processor for Pfam Domains
Fetches protein data from InterPro API and stores in Supabase
"""

import sys, errno, re, json, ssl
from urllib import request
from urllib.error import HTTPError
from time import sleep
from supabase import create_client, Client
from datetime import datetime
import traceback

# Configuration with dynamic PF IDs
# List of Pfam domains to process (normalized to uppercase)
PFAM_DOMAINS = [
    "PF03245", "PF16754", "PF11860", "PF13702", "PF00959", "PF00182","PF00704",
    "PF01374", "PF05838", "PF18013", "PF04965", "PF01183", "PF00722", "PF05193", 
    "PF01551", "PF00675", "PF01435", "PF01433", "PF10502", "PF00246", "PF03572", 
    "PF00814", "PF17900", "PF01510", "PF01520", "PF05257", "PF06347", "PF08239", 
    "PF08460", "PF01476", "PF14859", "PF01024", "PF11429"
]

# Base URL template
BASE_URL_TEMPLATE = "https://www.ebi.ac.uk:443/interpro/api/protein/UniProt/entry/all/pfam/{pfam_id}/?page_size=300&extra_fields=sequence"
HEADER_SEPARATOR = "|"
LINE_LENGTH = 80

# Supabase Configuration
SUPABASE_URL = "https://plgcegacfsyezmpazunm.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InBsZ2NlZ2FjZnN5ZXptcGF6dW5tIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NTczMzQ3NDgsImV4cCI6MjA3MjkxMDc0OH0.XUh9P9LJw_IGQKx505RBd9qZN-_7UzaB5p_eqx4RgWo"

# Initialize Supabase client
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

def extract_protein_data(item):
    """Extract relevant data from a protein item"""
    metadata = item.get("metadata", {})
    
    # Extract source organism data
    source_organism = metadata.get("source_organism", {})
    
    # Get sequence
    sequence = item.get("extra_fields", {}).get("sequence", "")
    
    # Process entries
    entries = item.get("entries", [])
    entries_header = None
    
    # Initialize entry-specific fields
    fragment_dc_status = None
    representative = None
    score = None
    entry_source_database = None
    entry_integrated = None
    
    if entries:
        # Build entries header for FASTA
        try:
            entries_header = "-".join(
                [entry["accession"] + "(" + ";".join(
                    [
                        ",".join(
                            [ str(fragment["start"]) + "..." + str(fragment["end"]) 
                              for fragment in locations["fragments"]]
                        ) for locations in entry.get("entry_protein_locations", [])
                    ]
                ) + ")" for entry in entries]
            )
        except Exception as e:
            print(f"Warning: Error building entries header for {metadata.get('accession')}: {e}")
        
        # Extract details from the first entry
        if entries[0]:
            first_entry = entries[0]
            entry_source_database = first_entry.get("source_database")
            entry_integrated = first_entry.get("entry_integrated")
            
            # Extract details from the first entry_protein_location
            entry_locations = first_entry.get("entry_protein_locations", [])
            if entry_locations and len(entry_locations) > 0:
                first_location = entry_locations[0]
                representative = first_location.get("representative")
                score = first_location.get("score")
                
                # Extract fragment dc-status only
                fragments = first_location.get("fragments", [])
                if fragments and len(fragments) > 0:
                    first_fragment = fragments[0]
                    fragment_dc_status = first_fragment.get("dc-status")
    
    # Build protein data dictionary
    protein_data = {
        # Required fields
        "accession": metadata.get("accession"),
        "name": metadata.get("name"),
        "sequence": sequence,
        
        # FASTA fields
        "entries": json.dumps(entries) if entries else None,
        "entries_header": entries_header,
        
        # Entry specific fields
        "fragment_dc_status": fragment_dc_status,
        "representative": representative,
        "score": float(score) if score else None,
        "entry_source_database": entry_source_database,
        "entry_integrated": entry_integrated,
        
        # Additional metadata
        "source_database": metadata.get("source_database"),
        "length": metadata.get("length"),
        "source_organism_taxid": source_organism.get("taxId"),
        "source_organism_scientific_name": source_organism.get("scientificName"),
        "source_organism_full_name": source_organism.get("fullName"),
        "gene": metadata.get("gene"),
        "in_alphafold": metadata.get("in_alphafold", False)
    }
    
    return protein_data

def batch_insert_proteins(proteins):
    """Insert a batch of proteins - no duplicate checking"""
    inserted = 0
    skipped = 0
    
    print(f"🔄 Attempting to process batch of {len(proteins)} proteins...")
    
    for protein in proteins:
        try:
            # Only insert - no duplicate checking or updating
            result = supabase.table('proteins').insert(protein).execute()
            inserted += 1
            if inserted % 10 == 0:  # Show progress every 10 insertions
                print(f"   ✅ Inserted {inserted} proteins so far...")
        except Exception as e:
            print(f"❌ Failed to insert {protein.get('accession', 'Unknown')}: {e}")
            skipped += 1
    
    print(f"📊 Batch complete: {inserted} inserted, 0 updated, {skipped} skipped")
    return {'inserted': inserted, 'updated': 0, 'skipped': skipped}
    """Insert or update a batch of proteins"""
    inserted = 0
    updated = 0
    skipped = 0
    
    print(f"🔄 Attempting to process batch of {len(proteins)} proteins...")
    
    for protein in proteins:
        try:
            # Try to insert
            result = supabase.table('proteins').insert(protein).execute()
            inserted += 1
            if inserted % 10 == 0:  # Show progress every 10 insertions
                print(f"   ✅ Inserted {inserted} proteins so far...")
        except Exception as e:
            if "duplicate key" in str(e) or "already exists" in str(e).lower():
                # If duplicate, update instead
                try:
                    result = supabase.table('proteins').update(protein).eq('accession', protein['accession']).execute()
                    updated += 1
                    if updated % 10 == 0:  # Show progress every 10 updates
                        print(f"   🔄 Updated {updated} proteins so far...")
                except Exception as update_error:
                    print(f"❌ Failed to update {protein.get('accession', 'Unknown')}: {update_error}")
                    skipped += 1
            else:
                print(f"❌ Failed to insert {protein.get('accession', 'Unknown')}: {e}")
                skipped += 1
    
    print(f"📊 Batch complete: {inserted} inserted, {updated} updated, {skipped} skipped")
    return {'inserted': inserted, 'updated': updated, 'skipped': skipped}

def process_pfam_domain(pfam_id):
    """Process all proteins for a single Pfam domain"""
    
    # Create URL for this specific Pfam domain
    base_url = BASE_URL_TEMPLATE.format(pfam_id=pfam_id)
    
    # Disable SSL verification to avoid config issues
    context = ssl._create_unverified_context()
    next_url = base_url
    
    attempts = 0
    batch_proteins = []
    domain_total = 0
    domain_skipped = 0
    domain_updated = 0
    
    print(f"\n🧬 Processing domain {pfam_id}")
    print("-" * 40)
    
    while next_url:
        try:
            req = request.Request(next_url, headers={"Accept": "application/json"})
            res = request.urlopen(req, context=context)
            
            if res.status == 408:
                print(f"⏳ API timeout for {pfam_id}, waiting 61 seconds...")
                sleep(61)
                continue
            elif res.status == 204:
                print(f"✅ No more data for {pfam_id}")
                break
                
            payload = json.loads(res.read().decode())
            next_url = payload["next"]
            attempts = 0
            
            print(f"📦 Processing page with {len(payload['results'])} proteins for {pfam_id}...")
            
        except HTTPError as e:
            if e.code == 408:
                print(f"⏳ HTTP 408 timeout for {pfam_id}, waiting 61 seconds...")
                sleep(61)
                continue
            else:
                if attempts < 3:
                    attempts += 1
                    print(f"❌ Error for {pfam_id} (attempt {attempts}/3), retrying in 61 seconds...")
                    sleep(61)
                    continue
                else:
                    print(f"❌ FATAL ERROR for {pfam_id} - Last URL: {next_url}")
                    print(f"   Skipping to next domain...")
                    break  # Skip to next domain instead of crashing
        
        # Process each protein
        for item in payload["results"]:
            try:
                protein_data = extract_protein_data(item)
                batch_proteins.append(protein_data)
                
                # Insert in batches of 100 
                if len(batch_proteins) >= 100:
                    results = batch_insert_proteins(batch_proteins)
                    domain_total += results['inserted']
                    domain_updated += results['updated']
                    domain_skipped += results['skipped']
                    batch_proteins = []
                    
            except Exception as e:
                print(f"❌ Error processing protein in {pfam_id}: {e}")
                print(f"   Accession: {item.get('metadata', {}).get('accession', 'Unknown')}")
        
        # Don't overload the server
        if next_url:
            sleep(1)
    
    # Insert any remaining proteins
    if batch_proteins:
        results = batch_insert_proteins(batch_proteins)
        domain_total += results['inserted']
        domain_updated += results['updated']
        domain_skipped += results['skipped']
    
    print(f"✅ Completed {pfam_id}: {domain_total} new, {domain_updated} updated, {domain_skipped} skipped")
    
    return {
        'pfam_id': pfam_id,
        'inserted': domain_total,
        'updated': domain_updated,
        'skipped': domain_skipped
    }

def store_all_domains_in_supabase():
    """Process all Pfam domains sequentially"""
    
    start_time = datetime.now()
    total_stats = {
        'total_inserted': 0,
        'total_updated': 0,
        'total_skipped': 0,
        'domains_processed': 0,
        'domains_failed': 0,
        'domain_results': []
    }
    
    print(f"🚀 Starting multi-domain protein retrieval at {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"📊 Processing {len(PFAM_DOMAINS)} Pfam domains")
    print("=" * 60)
    
    for idx, pfam_id in enumerate(PFAM_DOMAINS, 1):
        print(f"\n[{idx}/{len(PFAM_DOMAINS)}] Processing {pfam_id}")
        
        try:
            result = process_pfam_domain(pfam_id)
            total_stats['total_inserted'] += result['inserted']
            total_stats['total_updated'] += result['updated']
            total_stats['total_skipped'] += result['skipped']
            total_stats['domains_processed'] += 1
            total_stats['domain_results'].append(result)
            
            # Brief pause between domains
            if idx < len(PFAM_DOMAINS):
                print(f"⏸️  Pausing 2 seconds before next domain...")
                sleep(2)
                
        except Exception as e:
            print(f"❌ Failed to process {pfam_id}: {e}")
            total_stats['domains_failed'] += 1
            total_stats['domain_results'].append({
                'pfam_id': pfam_id,
                'error': str(e),
                'inserted': 0,
                'updated': 0,
                'skipped': 0
            })
    
    # Print summary
    end_time = datetime.now()
    duration = end_time - start_time
    
    print("\n" + "=" * 60)
    print("🎉 MULTI-DOMAIN PROCESSING COMPLETE!")
    print("=" * 60)
    print(f"📊 Overall Statistics:")
    print(f"   - Domains processed: {total_stats['domains_processed']}/{len(PFAM_DOMAINS)}")
    print(f"   - Domains failed: {total_stats['domains_failed']}")
    print(f"   - Total proteins inserted: {total_stats['total_inserted']}")
    print(f"   - Total proteins updated: {total_stats['total_updated']}")
    print(f"   - Total proteins skipped: {total_stats['total_skipped']}")
    print(f"   - Total duration: {duration}")
    
    print(f"\n📋 Per-domain breakdown:")
    for result in total_stats['domain_results']:
        if 'error' in result:
            print(f"   {result['pfam_id']}: ❌ Failed - {result['error']}")
        else:
            print(f"   {result['pfam_id']}: {result['inserted']} new, {result['updated']} updated, {result['skipped']} skipped")
    
    return total_stats

def test_supabase_connection():
    """Test connection and show per-domain statistics"""
    try:
        # Count total proteins
        result = supabase.table('proteins').select('accession', count='exact').execute()
        count = getattr(result, 'count', 0)
        
        print(f"✅ Connection successful!")
        print(f"📊 Current database statistics:")
        print(f"   - Total proteins: {count}")
        
        if count > 0:
            # Get domain distribution from entries
            proteins_with_entries = supabase.table('proteins').select('entries').execute()
            
            domain_counts = {}
            for protein in proteins_with_entries.data:
                if protein.get('entries'):
                    try:
                        entries = json.loads(protein['entries'])
                        for entry in entries:
                            domain = entry.get('accession')
                            if domain:
                                domain_counts[domain] = domain_counts.get(domain, 0) + 1
                    except:
                        pass
            
            print(f"\n📊 Domain distribution (top 10):")
            for domain, count in sorted(domain_counts.items(), key=lambda x: x[1], reverse=True)[:10]:
                print(f"   - {domain}: {count} proteins")
        
        return True
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        return False

def process_domain_subset(start_index=0, end_index=None):
    """Process only a subset of domains (useful for testing or partial runs)"""
    global PFAM_DOMAINS
    
    if end_index is None:
        subset = PFAM_DOMAINS[start_index:]
    else:
        subset = PFAM_DOMAINS[start_index:end_index]
    
    print(f"Processing domains {start_index} to {end_index}: {subset}")
    
    # Temporarily replace the full list
    original = PFAM_DOMAINS
    PFAM_DOMAINS = subset
    
    try:
        result = store_all_domains_in_supabase()
    finally:
        PFAM_DOMAINS = original
    
    return result

def main():
    """Main execution function"""
    print("✅ Supabase client initialized")
    print(f"📍 Connected to: {SUPABASE_URL}")
    print(f"📋 Will process {len(PFAM_DOMAINS)} Pfam domains")
    
    # Test connection
    print("\n🔍 Testing Supabase connection...")
    if not test_supabase_connection():
        print("❌ Failed to connect to Supabase. Exiting.")
        sys.exit(1)
    
    # Run the multi-domain import
    try:
        stats = store_all_domains_in_supabase()
        print("\n✅ Processing completed successfully!")
    except KeyboardInterrupt:
        print("\n⏹️ Processing interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Processing failed: {e}")
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()