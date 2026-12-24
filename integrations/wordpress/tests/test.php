<?php
/** Runs the plugin against small stand-ins for WordPress and Gravity Forms: `php test.php`. */
error_reporting( E_ALL );
set_error_handler( function ( $no, $text, $file, $line ) { throw new ErrorException( "$text at $line" ); } );
define( 'ABSPATH', '/' );
class WP_Error {}
class Gone extends Exception {}
class W { public static $options = array(), $meta = array(), $notes = array(), $sent = array(), $cron = array(), $reply, $entries = array(), $can = true, $nonce = true, $to; }
function add_filter() {} function add_action() {} function add_options_page() {}
function apply_filters( $n, $v ) { return $v; }
function get_option( $n, $d ) { return W::$options[ $n ] ?? $d; }
function get_transient( $n ) { return W::$options[ "t_$n" ] ?? false; }
function set_transient( $n, $v, $t ) { W::$options[ "t_$n" ] = $v; W::$options['ttl'] = $t; }
function delete_transient( $n ) { unset( W::$options[ "t_$n" ] ); }
function update_option( $n, $v ) { W::$options[ $n ] = $v; }
function wp_parse_args( $a, $d ) { return array_merge( $d, $a ); }
function wp_parse_url( $u ) { return parse_url( $u ); }
function wp_strip_all_tags( $s ) { return strip_tags( $s ); }
function wp_json_encode( $v ) { return json_encode( $v ); }
function wp_unslash( $v ) { return is_array( $v ) ? array_map( 'wp_unslash', $v ) : stripslashes( $v ); }
function untrailingslashit( $s ) { return rtrim( $s, '/' ); }
function home_url() { return 'https://site.example'; }
function admin_url( $p ) { return "https://site.example/wp-admin/$p"; }
function add_query_arg( $a, $u ) { return $u . '&' . http_build_query( $a ); }
function wp_safe_redirect( $u ) { W::$to = $u; throw new Gone(); }
function wp_die() { throw new Gone( 'denied' ); }
function current_user_can() { return W::$can; }
function check_admin_referer() { if ( ! W::$nonce ) { wp_die(); } }
function is_wp_error( $v ) { return $v instanceof WP_Error; }
function wp_remote_request( $u, $a ) { W::$sent[] = array( $u, $a ); if ( W::$reply instanceof Exception ) { throw W::$reply; } return W::$reply; }
function wp_remote_retrieve_response_code( $r ) { return $r[0]; }
function wp_remote_retrieve_body( $r ) { return $r[1]; }
function wp_schedule_single_event( $t, $h, $a ) { W::$cron[] = array( $t - time(), $h, $a ); }
function wp_clear_scheduled_hook( $h, $a ) { W::$cron = array_values( array_filter( W::$cron, function ( $c ) use ( $h, $a ) { return $c[1] !== $h || $c[2] !== $a; } ) ); }
function gform_get_meta( $id, $k ) { return W::$meta[ $id ][ $k ] ?? false; }
function gform_update_meta( $id, $k, $v ) { W::$meta[ $id ][ $k ] = $v; }
function sanitize_key( $s ) { return preg_replace( '/[^a-z0-9_-]/', '', $s ); }
function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
function esc_attr( $s ) { return esc_html( $s ); } function esc_textarea( $s ) { return esc_html( $s ); }
function esc_url( $s, $p = null ) { return preg_match( '/^https?:/', $s ) ? esc_html( $s ) : ''; }
function esc_url_raw( $s ) { return $s; }
function nocache_headers() {} function wp_nonce_field() {} function submit_button() {}
class GFAPI {
	public static function get_form( $id ) { return form(); }
	public static function get_forms() { return array( form() ); }
	public static function get_entry( $id ) { return W::$entries[ $id ] ?? new WP_Error(); }
	public static function get_entries( $f, $c, $s, $p ) { return array_slice( array_values( W::$entries ), $p['offset'], $p['page_size'] ); }
	public static function add_note( $id, $u, $n, $text ) { W::$notes[] = $text; }
}
function field( $id, $type, $label, $inputs = null, $more = array() ) { return (object) ( $more + array( 'id' => $id, 'type' => $type, 'label' => $label, 'inputs' => $inputs ) ); }
function form() {
	return array( 'id' => 9, 'title' => 'فرم', 'fields' => array(
		field( 1, 'text', 'نام' ), field( 2, 'text', 'نام خانوادگی' ), field( 3, 'phone', 'موبایل' ), field( 4, 'radio', 'جنسیت' ),
		field( 5, 'date', 'تولد' ), field( 6, 'number', 'وزن' ), field( 7, 'multi_choice', 'روزها', array( array( 'id' => '7.1' ), array( 'id' => '7.2' ) ) ),
		field( 8, 'fileupload', 'عکس' ), field( 10, 'product', 'محصول' ), field( 11, 'total', 'جمع' ), field( 12, 'html', 'راهنما' ),
	) );
}
function entry( $over = array() ) {
	return $over + array( 'id' => '50', 'form_id' => '9', 'status' => 'active', 'date_created' => '2026-12-20 08:30:00', '1' => 'سارا', '2' => 'رضایی', '3' => '۰۹۱۲۱۱۱۲۲۳۳',
		'4' => 'خانم', '5' => '1374-01-23', '6' => '۶۰٫۵ کیلو', '7.1' => 'شنبه', '7.2' => '', '8' => 'https://site.example/a.zip', '10' => 'برنامه|14000000', '11' => '14000000' );
}
function check( $ok, $what ) { if ( ! $ok ) { throw new Exception( "FAILED: $what" ); } echo "ok  $what\n"; }
function fresh( $over = array(), $url = 'https://panel.example/' ) {
	W::$meta = W::$notes = W::$sent = W::$cron = array();
	$map = $over + array( 'intent' => 'SIGNUP', 'person' => array( 'name' => array( '1', '2' ), 'phone' => '3', 'gender' => '4', 'birth_date' => '5' ),
		'gender_values' => array( 'خانم' => 'FEMALE' ), 'measurement' => array( 'weight' => '6' ), 'order' => array( 'product' => '10', 'total' => '11', 'divide' => 10 ) );
	W::$options = array( 'gymcore_forms' => array( 'url' => $url, 'key' => 'SECRET-KEY', 'mapping' => json_encode( array( '9' => $map ) ) ) );
	W::$reply = array( 201, json_encode( array( 'status' => 'created', 'username' => 'user123456', 'password' => 'pa<ss>word1', 'login_url' => 'https://panel.example/login', 'telegram_url' => 'https://t.me/b?start=rg_TOKEN', 'bale_url' => null ) ) );
}
function confirm( $text = '<p>ممنون</p>', $over = array() ) { return GymCore_Forms::confirmation( $text, form(), entry( $over ), true ); }
function act( $name ) { try { GymCore_Forms::$name(); } catch ( Gone $e ) { return $e->getMessage(); } }
function body( $n = 0 ) { return json_decode( W::$sent[ $n ][1]['body'], true ); }

require is_file( __DIR__ . '/gymcore-forms.php' ) ? __DIR__ . '/gymcore-forms.php' : __DIR__ . '/../gymcore-forms/gymcore-forms.php';

fresh();
$html = confirm();
$sent = body();
if ( isset( $argv[1] ) || getenv( 'SHOW' ) ) { echo W::$sent[0][1]['body'], "\n"; }
check( $sent['person']['name'] === 'سارا رضایی' && $sent['person']['gender'] === 'FEMALE' && $sent['person']['birth_date'] === '1374-01-23', 'the person is mapped' );
check( $sent['measurement']['weight'] === 60.5, 'Persian digits and units become a number' );
check( $sent['order'] === array( 'product' => 'برنامه', 'amount' => 1400000, 'coupon' => null, 'payment_method' => null ), 'the price is a whole number in Toman' );
check( $sent['submitted_at'] === '2026-12-20T08:30:00Z' && $sent['mode'] === 'live', 'time is UTC and the mode is live' );
check( in_array( array( 'label' => 'روزها', 'value' => array( 'شنبه' ) ), $sent['answers'], true ) && count( $sent['answers'] ) === 4, 'other answers go as they are' );
check( $sent['files'][0]['url'] === 'https://site.example/a.zip', 'files go as links' );
list( $url, $args ) = W::$sent[0];
check( $url === 'https://panel.example/api/site/registrations' && $args['redirection'] === 0 && $args['headers']['Authorization'] === 'Bearer SECRET-KEY', 'the key goes to one address, with no redirects' );
check( strpos( $html, '<p>ممنون</p>' ) === 0 && strpos( $html, 'pa&lt;ss&gt;word1' ) && strpos( $html, 'rg_TOKEN' ) && ! strpos( $html, 'شروع ربات بله' ), 'the login is shown, escaped, with the bots that exist' );
check( strpos( $html, 'رسید' ) !== false, 'a paid order asks for the receipt' );
$kept = json_encode( array( W::$meta, W::$notes, W::$options, W::$cron ) );
check( strpos( $kept, 'word1' ) === false && strpos( $kept, 'TOKEN' ) === false, 'the password and the token are kept nowhere' );
check( confirm() === '<p>ممنون</p>' && count( W::$sent ) === 1, 'an entry is sent once' );

fresh( array( 'confirmation' => 'replace' ) );
check( strpos( confirm(), 'ممنون' ) === false, 'the confirmation can be replaced' );
fresh( array( 'intent' => 'LEAD' ) );
check( confirm() === '<p>ممنون</p>' && count( W::$sent ) === 1, 'a lead sees only the site\'s own text' );
fresh();
check( confirm( array( 'redirect' => 'https://pay.example' ) ) === array( 'redirect' => 'https://pay.example' ) && body()['mode'] === 'retry', 'a redirect is left alone' );
fresh();
confirm( 'x', array( 'status' => 'spam' ) );
GymCore_Forms::confirmation( 'x', form(), array() );
check( W::$sent === array(), 'spam and a saved draft are not sent' );
fresh();
W::$options['gymcore_forms']['mapping'] = '{}';
check( confirm() === '<p>ممنون</p>' && W::$sent === array(), 'a form that is not mapped is left alone' );
fresh( array(), 'http://panel.example' );
confirm();
check( W::$sent === array(), 'the key never goes over plain http' );

foreach ( array( new WP_Error(), array( 503, '' ), array( 429, '{}' ) ) as $reply ) {
	fresh();
	W::$reply = $reply;
	check( strpos( confirm(), 'مربی برایتان می‌فرستد' ) !== false && W::$cron === array( array( 300, 'gymcore_forms_retry', array( 50 ) ) ), 'a passing failure is tried again later' );
}
W::$entries = array( 50 => entry() );
for ( $i = 0; $i < 9; $i++ ) { GymCore_Forms::retry( 50 ); }
check( array_column( W::$cron, 0 ) === array( 300, 1800, 7200, 43200, 86400 ), 'and given up after a day' );
fresh();
W::$reply = array( 503, '' );
confirm();
W::$reply = array( 200, '{"status":"received"}' );
GymCore_Forms::retry( 50 );
GymCore_Forms::retry( 50 );
check( count( W::$sent ) === 2 && body( 1 )['mode'] === 'retry' && W::$sent[0][1]['headers']['Idempotency-Key'] === W::$sent[1][1]['headers']['Idempotency-Key'], 'a retry has the same key and stops when it arrives' );
fresh();
W::$reply = new Exception( 'PHP died' );
try { confirm(); } catch ( Exception $e ) { $died = $e->getMessage(); }
check( 'PHP died' === $died && W::$cron === array( array( 300, 'gymcore_forms_retry', array( 50 ) ) ), 'a send cut off in the middle is still tried again' );
W::$reply = array( 200, '{"status":"received"}' );
GymCore_Forms::retry( 50 );
check( count( W::$sent ) === 2 && W::$cron === array(), 'and once it arrives nothing is left waiting' );
fresh();
W::$reply = array( 401, '{}' );
confirm();
check( W::$cron === array() && W::$notes === array( 'GymCore: refused (401)' ), 'a wrong key is not tried again' );

fresh();
W::$reply = array( 200, '{"status":"received"}' );
W::$entries = array();
for ( $i = 1; $i <= 20; $i++ ) { W::$entries[ $i ] = entry( array( 'id' => (string) $i ) ); }
W::$meta[1]['gymcore_status'] = 'sent';
act( 'send_waiting' );
check( count( W::$sent ) === 15 && body()['mode'] === 'import' && strpos( W::$to, 'sent=15&left=4' ), 'old entries go in small groups, as history' );
act( 'send_waiting' );
check( count( W::$sent ) === 19 && strpos( W::$to, 'left=0' ), 'and the next group finishes' );
fresh();
W::$reply = array( 500, '' );
act( 'send_waiting' );
check( count( W::$sent ) === 1 && strpos( W::$to, 'stopped=1' ), 'the import stops at the first failure' );
W::$can = false;
check( act( 'send_waiting' ) === 'denied' && act( 'save' ) === 'denied', 'only an administrator may' );
W::$can = true;
W::$nonce = false;
check( act( 'save' ) === 'denied', 'and only from the settings page' );
W::$nonce = true;
fresh();
$_POST = array( 'url' => 'https://new.example', 'key' => '', 'mapping' => '{\"3\":{\"intent\":\"LEAD\"}}' );
act( 'save' );
check( W::$options['gymcore_forms']['key'] === 'SECRET-KEY' && W::$options['gymcore_forms']['url'] === 'https://new.example', 'an empty key keeps the old one' );
foreach ( array( array( 'http://x.y', '{}', 'url' ), array( 'https://x.y', '{', 'json' ), array( 'https://x.y', '{"3":{"intent":"X"}}', 'mapping' ) ) as $c ) {
	check( GymCore_Forms::problem( $c[0], $c[1] ) === $c[2], "bad settings are refused: $c[2]" );
}
ob_start();
GymCore_Forms::page();
$html = ob_get_clean();
check( strpos( $html, 'SECRET-KEY' ) === false, 'the settings page never prints the key' );
check( strpos( $html, 'name="forms[9][person][phone]"' ) && strpos( $html, '<option value="3" selected>موبایل' ), 'a new form is offered with its fields guessed' );
$chosen = array( 'intent' => 'SIGNUP', 'confirmation' => 'append', 'divide' => '10', 'catalog' => '1', 'person' => array( 'name' => '1', 'family' => '2', 'phone' => '3', 'gender' => '4', 'job' => '' ),
	'gender' => array( 'MALE' => 'مرد، آقا', 'FEMALE' => 'زن، خانم' ), 'measurement' => array( 'weight' => '6' ), 'order' => array( 'product' => '10', 'total' => '11' ) );
$_POST = array( 'url' => 'https://new.example', 'key' => '', 'forms' => array( '9' => $chosen ) );
act( 'save' );
$made = json_decode( W::$options['gymcore_forms']['mapping'], true );
check( $made['9']['person'] === array( 'name' => array( '1', '2' ), 'phone' => '3', 'gender' => '4' ) && $made['3']['intent'] === 'LEAD', 'choices become the mapping; other forms stay' );
$sent = GymCore_Forms::payload( form(), entry(), $made['9'], 'live' );
check( $sent['person']['name'] === 'سارا رضایی' && $sent['person']['gender'] === 'FEMALE' && $sent['measurement']->weight === 60.5 && $sent['order']['amount'] === 1400000, 'and read an entry rightly' );
ob_start();
GymCore_Forms::page();
check( strpos( ob_get_clean(), '<option value="1,2" selected>' ), 'a saved choice is shown again' );
$_POST['forms']['9']['intent'] = '';
act( 'save' );
check( ! isset( json_decode( W::$options['gymcore_forms']['mapping'], true )['9'] ), 'a form can be switched off' );

fresh();
confirm( 'x', array( '10' => '', '10.1' => 'دورهٔ تکی' ) );
check( body()['order']['product'] === 'دورهٔ تکی', 'a hidden product is read too' );

fresh( array( 'person' => array( 'name' => '1', 'goal' => '2' ), 'order' => array( 'product' => '10', 'divide' => 10, 'catalog' => true ) ) );
$shop = function () {
	return array( 'id' => 9, 'title' => 'فرم', 'fields' => array(
		field( 1, 'text', 'نام' ), field( 2, 'radio', 'هدف', null, array( 'choices' => array( array( 'text' => 'کاهش' ), array( 'text' => 'افزایش' ) ), 'isRequired' => true ) ),
		field( 3, 'textarea', 'توضیح', null, array( 'isRequired' => true, 'conditionalLogic' => array( 'x' ) ) ), field( 6, 'number', 'وزن' ),
		field( 7, 'multi_choice', 'روزها', null, array( 'inputType' => 'checkbox', 'choices' => array( array( 'text' => 'شنبه' ), array( 'text' => 'یکشنبه' ) ) ) ),
		field( 10, 'product', 'محصول', null, array( 'inputType' => 'select', 'choices' => array( array( 'text' => 'یک ماهه', 'price' => '14,000,000 ریال' ) ) ) ), field( 12, 'html', 'راهنما' ),
	) );
};
$map = json_decode( W::$options['gymcore_forms']['mapping'], true )['9'];
$got = GymCore_Forms::catalog_of( $shop(), $map );
check( $got['products'] === array( array( 'title' => 'یک ماهه', 'price' => 1400000 ) ), 'courses are copied with whole Toman prices' );
check( array_column( $got['questions'], 'kind', 'label' ) === array( 'هدف' => 'CHOICE', 'توضیح' => 'LONG', 'روزها' => 'MULTI' ), 'only what the panel does not ask by itself becomes a question' );
check( array_column( $got['questions'], 'required' ) === array( true, false, false ), 'a conditional field is never demanded' );
W::$reply = array( 200, '{"added":3}' );
act( 'copy_catalog' );
check( W::$sent[0][0] === 'https://panel.example/api/site/catalog' && strpos( W::$to, 'copied=3' ), 'the list is sent to the panel' );

W::$sent = array();
W::$reply = array( 200, json_encode( array( array( 'id' => 1, 'title' => 'سه ماهه', 'price' => 2500000 ) ) ) );
$filled = GymCore_Forms::fill_products( $shop() );
GymCore_Forms::fill_products( $shop() );
check( $filled['fields'][5]->choices[0]['price'] === '25000000' && $filled['fields'][5]->choices[0]['value'] === 'سه ماهه', 'the form sells what the panel sells' );
check( count( W::$sent ) === 1 && W::$options['ttl'] === 300, 'the list is kept for five minutes' );
delete_transient( GymCore_Forms::CATALOG );
W::$reply = new WP_Error();
check( GymCore_Forms::fill_products( $shop() )['fields'][5]->choices[0]['text'] === 'سه ماهه' && W::$options['ttl'] === 60, 'an unreachable panel leaves the last list' );
delete_transient( GymCore_Forms::CATALOG );
unset( W::$options[ GymCore_Forms::CATALOG ] );
check( GymCore_Forms::fill_products( $shop() )['fields'][5]->choices[0]['text'] === 'یک ماهه', 'and with no list at all, the form\'s own' );
echo "all passed\n";
