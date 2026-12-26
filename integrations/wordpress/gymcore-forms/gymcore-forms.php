<?php
/**
 * Plugin Name: GymCore Forms
 * Description: Sends Gravity Forms entries to a GymCore panel and shows the new student their login and bot links.
 * Version: 1.2.0
 * Requires at least: 6.0
 * Requires PHP: 7.4
 * License: MIT
 *
 * Nothing about one coach, site or form is in this file: which form does what is the "mapping"
 * on Settings > GymCore Forms. The API format is docs/site-forms.md in the GymCore repository.
 *
 * The password in the answer is shown once and never stored, logged or put in an entry note.
 */

defined( 'ABSPATH' ) || exit;

final class GymCore_Forms {
	const OPTION  = 'gymcore_forms';
	const STATUS  = 'gymcore_status';   // sending | sent | failed | refused
	const TRIES   = 'gymcore_tries';
	const CRON    = 'gymcore_forms_retry';
	const DELAYS  = array( 300, 1800, 7200, 43200, 86400 );
	const INTENTS = array( 'LEAD', 'SIGNUP', 'RENEWAL' );
	const SIZES   = array( 'weight', 'chest', 'waist', 'abdomen', 'hip', 'thigh', 'calf', 'biceps', 'wrist' );
	const PERSON  = array( 'name' => 'نام', 'family' => 'نام خانوادگی (اگر جداست)', 'phone' => 'موبایل', 'email' => 'ایمیل', 'gender' => 'جنسیت', 'birth_date' => 'تاریخ تولد', 'height_cm' => 'قد', 'job' => 'شغل', 'goal' => 'هدف' );
	const BODY    = array( 'weight' => 'وزن', 'chest' => 'دور سینه', 'waist' => 'دور کمر', 'abdomen' => 'دور شکم', 'hip' => 'دور باسن', 'thigh' => 'دور ران', 'calf' => 'دور ساق', 'biceps' => 'دور بازو', 'wrist' => 'دور مچ' );
	const ORDER   = array( 'product' => 'دوره یا محصول', 'total' => 'مبلغ نهایی', 'coupon' => 'کد تخفیف', 'payment_method' => 'روش پرداخت' );
	const BATCH   = 15;
	const CATALOG = 'gymcore_forms_catalog';

	public static function boot() {
		// Late, so the site's own confirmation is complete before we add to it.
		add_filter( 'gform_confirmation', array( __CLASS__, 'confirmation' ), 90, 4 );
		// The panel's own list of courses and prices, where the mapping asks for it.
		foreach ( array( 'gform_pre_render', 'gform_pre_validation', 'gform_pre_submission_filter' ) as $hook ) {
			add_filter( $hook, array( __CLASS__, 'fill_products' ) );
		}
		add_action( self::CRON, array( __CLASS__, 'retry' ) );
		add_action( 'admin_menu', array( __CLASS__, 'menu' ) );
		add_action( 'admin_post_gymcore_forms_save', array( __CLASS__, 'save' ) );
		add_action( 'admin_post_gymcore_forms_copy', array( __CLASS__, 'copy_catalog' ) );
		add_action( 'admin_post_gymcore_forms_send', array( __CLASS__, 'send_waiting' ) );
	}

	public static function texts() {
		return apply_filters( 'gymcore_forms_texts', array(
			'created'  => 'حساب شما ساخته شد',
			'keep'     => 'نام کاربری و گذرواژه را همین حالا یادداشت کنید؛ دوباره نشان داده نمی‌شوند.',
			'username' => 'نام کاربری',
			'password' => 'گذرواژه',
			'login'    => 'ورود به پنل',
			'bots'     => 'برای دریافت برنامه و پیام‌ها، ربات تلگرام یا بله را از همین‌جا شروع کنید و سپس با نام کاربری و گذرواژهٔ بالا وارد پنل خود شوید.',
			'telegram' => 'شروع ربات تلگرام',
			'bale'     => 'شروع ربات بله',
			'receipt'  => 'پس از واریز، تصویر رسید را در صفحهٔ اول پنل بفرستید.',
			'existing' => 'فرم شما رسید. اگر از قبل حساب دارید، با همان وارد شوید؛ مربی این فرم را بررسی می‌کند.',
			'later'    => 'فرم شما ثبت شد. اطلاعات ورود به پنل را مربی برایتان می‌فرستد.',
		) );
	}

	/* ---------------------------------------------------------------- settings */

	private static function options() {
		return wp_parse_args( get_option( self::OPTION, array() ), array( 'url' => '', 'key' => '', 'mapping' => '{}' ) );
	}

	private static function key() {
		return defined( 'GYMCORE_FORMS_KEY' ) ? (string) GYMCORE_FORMS_KEY : (string) self::options()['key'];
	}

	private static function mapping( $form_id ) {
		$all = json_decode( self::options()['mapping'], true );
		$map = is_array( $all ) && isset( $all[ (string) $form_id ] ) ? $all[ (string) $form_id ] : null;
		return is_array( $map ) && in_array( $map['intent'] ?? '', self::INTENTS, true ) ? $map : null;
	}

	/** The key travels in a header, so only https; http is for a developer's own machine. */
	public static function valid_url( $url ) {
		$parts = wp_parse_url( $url );
		if ( empty( $parts['host'] ) || isset( $parts['user'] ) || isset( $parts['query'] ) ) {
			return false;
		}
		$scheme = $parts['scheme'] ?? '';
		return 'https' === $scheme || ( 'http' === $scheme && in_array( $parts['host'], array( 'localhost', '127.0.0.1' ), true ) );
	}

	/* ---------------------------------------------------------------- an entry to the API's format */

	public static function digits( $value ) {
		return str_replace(
			array( '۰', '۱', '۲', '۳', '۴', '۵', '۶', '۷', '۸', '۹', '٠', '١', '٢', '٣', '٤', '٥', '٦', '٧', '٨', '٩', '٫' ),
			array( '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '.' ),
			(string) $value
		);
	}

	private static function number( $value ) {
		return preg_match( '/^\s*(\d{1,6}(?:\.\d+)?)/', self::digits( $value ), $m ) ? (float) $m[1] : null;
	}

	/** Money stays a whole number all the way: "14,000,000.00" with 10 is 1400000. */
	public static function money( $value, $divide ) {
		$digits = preg_replace( '/[,\s٬]/u', '', self::digits( $value ) );
		return preg_match( '/^(\d{1,15})(?:\.\d+)?$/', $digits, $m ) ? intdiv( (int) $m[1], max( 1, (int) $divide ) ) : 0;
	}

	private static function raw( $entry, $ids ) {
		$parts = array();
		foreach ( (array) $ids as $id ) {
			$parts[] = trim( (string) ( $entry[ (string) $id ] ?? '' ) );
		}
		return trim( implode( ' ', array_filter( $parts, 'strlen' ) ) );
	}

	private static function cut( $value, $length ) {
		$value = trim( wp_strip_all_tags( (string) $value ) );
		return '' === $value ? null : mb_substr( $value, 0, $length );
	}

	public static function payload( $form, $entry, $map, $mode ) {
		$who    = $map['person'] ?? array();
		$get    = function ( $name ) use ( $who, $entry ) {
			return isset( $who[ $name ] ) ? self::raw( $entry, $who[ $name ] ) : '';
		};
		$birth  = self::digits( $get( 'birth_date' ) );
		$gender = ( $map['gender_values'] ?? array() )[ $get( 'gender' ) ] ?? null;
		$sizes  = array();
		foreach ( self::SIZES as $size ) {
			if ( isset( $map['measurement'][ $size ] ) ) {
				$sizes[ $size ] = self::number( self::raw( $entry, $map['measurement'][ $size ] ) );
			}
		}
		$order = null;
		if ( isset( $map['order'] ) ) {
			$o      = $map['order'];
			$pick   = function ( $name, $length ) use ( $o, $entry ) {
				$value = isset( $o[ $name ] ) ? self::raw( $entry, $o[ $name ] ) : '';
				if ( '' === $value && 'product' === $name && isset( $o[ $name ] ) ) {
					$value = self::raw( $entry, $o[ $name ] . '.1' );  // a single or hidden product
				}
				return self::cut( explode( '|', $value )[0], $length );  // a product is "name|price"
			};
			$order  = array(
				'product'        => $pick( 'product', 200 ),
				'amount'         => self::money( isset( $o['total'] ) ? self::raw( $entry, $o['total'] ) : '', $o['divide'] ?? 1 ),
				'coupon'         => $pick( 'coupon', 100 ),
				'payment_method' => $pick( 'payment_method', 200 ),
			);
		}
		return array(
			'version'      => 1,
			'mode'         => $mode,
			'intent'       => $map['intent'],
			'form_title'   => self::cut( $map['title'] ?? $form['title'] ?? '', 200 ),
			'submitted_at' => str_replace( ' ', 'T', $entry['date_created'] ) . 'Z',  // Gravity Forms keeps UTC
			'person'       => array(
				'name'       => self::cut( $get( 'name' ), 150 ),
				'phone'      => self::cut( $get( 'phone' ), 40 ),
				'email'      => self::cut( $get( 'email' ), 200 ),
				'gender'     => in_array( $gender, array( 'MALE', 'FEMALE' ), true ) ? $gender : null,
				'birth_date' => preg_match( '/^\d{4}-\d{2}-\d{2}$/', $birth ) ? $birth : null,
				'height_cm'  => self::number( $get( 'height_cm' ) ),
				'job'        => self::cut( $get( 'job' ), 150 ),
				'goal'       => self::cut( $get( 'goal' ), 300 ),
			),
			'measurement'  => (object) $sizes,
			'answers'      => self::answers( $form, $entry, $map ),
			'files'        => self::files( $form, $entry, $map ),
			'order'        => $order,
		);
	}

	private static function label( $field ) {
		$label = ! empty( $field->label ) ? $field->label : ( $field->adminLabel ?? '' );
		return self::cut( $label, 300 ) ?? '#' . $field->id;
	}

	/** Every answer as the visitor gave it, body numbers included, so nothing misread is lost. */
	private static function answers( $form, $entry, $map ) {
		$skip = array( 'html', 'section', 'page', 'captcha', 'password', 'creditcard', 'fileupload', 'product', 'total', 'coupon', 'consent' );
		$used = array_map( 'strval', array_merge(
			(array) ( $map['person']['name'] ?? array() ), (array) ( $map['person']['phone'] ?? array() ),
			(array) ( $map['person']['email'] ?? array() ), array_map( 'strval', array_values( array_diff_key( $map['order'] ?? array(), array( 'divide' => 1, 'catalog' => 1 ) ) ) )
		) );
		$answers = array();
		foreach ( $form['fields'] as $field ) {
			if ( in_array( $field->type, $skip, true ) || in_array( (string) $field->id, $used, true ) ) {
				continue;
			}
			$value = array();
			if ( ! empty( $field->inputs ) ) {
				foreach ( $field->inputs as $input ) {
					$value[] = self::cut( $entry[ (string) $input['id'] ] ?? '', 500 );
				}
				$value = array_values( array_filter( $value, 'is_string' ) );
			} else {
				$value = self::cut( $entry[ (string) $field->id ] ?? '', 3000 );
			}
			if ( $value ) {
				$answers[] = array( 'label' => self::label( $field ), 'value' => $value );
			}
		}
		return array_slice( $answers, 0, 200 );
	}

	private static function files( $form, $entry, $map ) {
		$files = array();
		foreach ( $form['fields'] as $field ) {
			$value = 'fileupload' === $field->type ? (string) ( $entry[ (string) $field->id ] ?? '' ) : '';
			$many  = json_decode( $value, true );
			foreach ( is_array( $many ) ? $many : array( $value ) as $url ) {
				if ( is_string( $url ) && 0 === strpos( $url, 'https://' ) && strlen( $url ) <= 2000 ) {
					$files[] = array( 'label' => self::label( $field ), 'url' => $url );
				}
			}
		}
		return array_slice( $files, 0, 10 );
	}

	/* ---------------------------------------------------------------- sending */

	/** One call to the panel; null when the settings are not usable. */
	private static function call( $method, $path, $body = null, $headers = array(), $timeout = 10 ) {
		$options = self::options();
		if ( ! self::valid_url( $options['url'] ) || '' === self::key() ) {
			return null;
		}
		$args = array(
			'method'      => $method,
			'timeout'     => $timeout,
			'redirection' => 0,  // the key must not follow a redirect to another host
			'headers'     => $headers + array( 'Content-Type' => 'application/json', 'Authorization' => 'Bearer ' . self::key() ),
		);
		if ( null !== $body ) {
			$args['body'] = wp_json_encode( $body );
		}
		return wp_remote_request( untrailingslashit( $options['url'] ) . '/api/site/' . $path, $args );
	}

	/** @return array{0:string,1:array} sent | failed (try again) | refused (a person must look), and the answer */
	private static function send( $form, $entry, $map, $mode ) {
		$key      = 'wp-' . substr( hash( 'sha256', home_url() ), 0, 16 ) . '-' . $entry['id'];
		$response = self::call( 'POST', 'registrations', self::payload( $form, $entry, $map, $mode ), array( 'Idempotency-Key' => $key ) );
		if ( null === $response ) {
			return array( 'refused', array( 'code' => 'settings' ) );
		}
		if ( is_wp_error( $response ) ) {
			return array( 'failed', array( 'code' => 'network' ) );
		}
		$code = (int) wp_remote_retrieve_response_code( $response );
		$body = json_decode( wp_remote_retrieve_body( $response ), true );
		if ( ( 200 === $code || 201 === $code ) && is_array( $body ) && isset( $body['status'] ) ) {
			return array( 'sent', $body );
		}
		// 401/422 will be the same next time; a 200 that isn't ours is a wrong address.
		$again = 408 === $code || 429 === $code || $code >= 500;
		return array( $again ? 'failed' : 'refused', array( 'code' => (string) $code ) );
	}

	/** Send one entry and remember how it went; the note says only the outcome. */
	private static function deliver( $form, $entry, $map, $mode ) {
		$id = (int) $entry['id'];
		gform_update_meta( $id, self::STATUS, 'sending', $form['id'] );
		list( $result, $body ) = self::send( $form, $entry, $map, $mode );
		gform_update_meta( $id, self::STATUS, $result, $form['id'] );
		$detail = 'sent' === $result ? sanitize_key( $body['status'] ) : $body['code'];
		GFAPI::add_note( $id, 0, 'GymCore', "GymCore: $result ($detail)" );
		return array( $result, $body );
	}

	private static function schedule( $entry_id, $form_id ) {
		$tries = (int) gform_get_meta( $entry_id, self::TRIES );
		if ( isset( self::DELAYS[ $tries ] ) ) {
			gform_update_meta( $entry_id, self::TRIES, $tries + 1, $form_id );
			wp_schedule_single_event( time() + self::DELAYS[ $tries ], self::CRON, array( (int) $entry_id ) );
		}
	}

	/** The next try is booked before this one: if PHP dies in the middle, the entry is not lost. */
	private static function attempt( $form, $entry, $map, $mode ) {
		$id = (int) $entry['id'];
		self::schedule( $id, $form['id'] );
		$answer = self::deliver( $form, $entry, $map, $mode );
		if ( 'failed' !== $answer[0] ) {
			wp_clear_scheduled_hook( self::CRON, array( $id ) );
		}
		return $answer;
	}

	public static function retry( $entry_id ) {
		$entry = GFAPI::get_entry( $entry_id );
		if ( is_wp_error( $entry ) || 'active' !== $entry['status'] || 'sent' === gform_get_meta( $entry_id, self::STATUS ) ) {
			return;
		}
		$map = self::mapping( $entry['form_id'] );
		if ( $map ) {
			self::attempt( GFAPI::get_form( $entry['form_id'] ), $entry, $map, 'retry' );
		}
	}

	/* ---------------------------------------------------------------- one list of courses */

	/** The panel's courses. When it can't be reached, the last list we saw, and no new try for a minute. */
	private static function catalog() {
		$list = get_transient( self::CATALOG );
		if ( is_array( $list ) ) {
			return $list;
		}
		$list     = (array) get_option( self::CATALOG, array() );
		$ttl      = 60;
		$response = self::call( 'GET', 'catalog', null, array(), 4 );
		if ( null !== $response && ! is_wp_error( $response ) && 200 === (int) wp_remote_retrieve_response_code( $response ) ) {
			$fresh = json_decode( wp_remote_retrieve_body( $response ), true );
			if ( is_array( $fresh ) ) {
				$list = $fresh;
				$ttl  = 300;
				update_option( self::CATALOG, $list, false );
			}
		}
		set_transient( self::CATALOG, $list, $ttl );
		return $list;
	}

	/** Put the panel's titles and prices in the form's product field; an empty list changes nothing. */
	public static function fill_products( $form ) {
		$map = is_array( $form ) && isset( $form['id'] ) ? self::mapping( $form['id'] ) : null;
		if ( empty( $map['order']['catalog'] ) || empty( $map['order']['product'] ) ) {
			return $form;
		}
		$list   = self::catalog();
		$divide = max( 1, (int) ( $map['order']['divide'] ?? 1 ) );
		foreach ( $form['fields'] as $field ) {
			if ( ! $list || (string) $field->id !== (string) $map['order']['product'] ) {
				continue;
			}
			if ( ! empty( $field->choices ) ) {
				$field->choices = array_map( function ( $one ) use ( $divide ) {
					return array( 'text' => $one['title'], 'value' => $one['title'], 'price' => (string) ( (int) $one['price'] * $divide ), 'isSelected' => false );
				}, $list );
			} else {
				foreach ( $list as $one ) {  // a form for one course: only its price is ours
					if ( trim( $one['title'] ) === trim( $field->label ) ) {
						$field->basePrice = (string) ( (int) $one['price'] * $divide );
					}
				}
			}
		}
		return $form;
	}

	private static function price( $value, $divide ) {
		return self::money( preg_replace( '/[^\d.]/', '', self::digits( $value ) ), $divide );
	}

	/** What the mapped forms sell and ask, in the panel's words. */
	public static function catalog_of( $form, $map ) {
		$products  = array();
		$questions = array();
		$kinds     = array( 'textarea' => 'LONG', 'radio' => 'CHOICE', 'select' => 'CHOICE', 'checkbox' => 'MULTI', 'multiselect' => 'MULTI', 'text' => 'TEXT', 'number' => 'TEXT' );
		// The panel asks these by itself.
		$known = array_diff_key( $map['person'] ?? array(), array( 'goal' => 1 ) );
		$used  = array( '' );
		foreach ( array_merge( array_values( $known ), array_values( $map['measurement'] ?? array() ), array_values( array_diff_key( $map['order'] ?? array(), array( 'divide' => 1, 'catalog' => 1 ) ) ) ) as $ids ) {
			$used = array_merge( $used, array_map( 'strval', (array) $ids ) );
		}
		$sold = (string) ( $map['order']['product'] ?? '' );
		foreach ( $form['fields'] as $field ) {
			$id = (string) $field->id;
			if ( '' !== $sold && $id === $sold ) {
				$rows = ! empty( $field->choices ) ? $field->choices : array( array( 'text' => $field->label, 'price' => $field->basePrice ?? '' ) );
				foreach ( $rows as $row ) {
					$products[] = array( 'title' => (string) self::cut( $row['text'], 200 ), 'price' => self::price( $row['price'] ?? '', $map['order']['divide'] ?? 1 ) );
				}
				continue;
			}
			$type = ! empty( $field->inputType ) ? $field->inputType : $field->type;
			$kind = $kinds[ $type ] ?? ( 'multi_choice' === $type ? 'MULTI' : null );
			if ( ! $kind || in_array( $id, $used, true ) ) {
				continue;
			}
			$options = array();
			if ( 'CHOICE' === $kind || 'MULTI' === $kind ) {
				foreach ( (array) ( $field->choices ?? array() ) as $choice ) {
					$options[] = (string) self::cut( $choice['text'], 300 );
				}
			}
			$questions[] = array(
				'label'    => self::label( $field ),
				'kind'     => $kind,
				'options'  => array_slice( $options, 0, 50 ),
				// A field shown only sometimes can't be demanded from everybody.
				'required' => ! empty( $field->isRequired ) && empty( $field->conditionalLogic ),
			);
		}
		return array( 'products' => $products, 'questions' => $questions );
	}

	/** Once, at the start: the panel gets what it does not have; nothing there is changed. */
	public static function copy_catalog() {
		self::guard( 'gymcore_forms_copy' );
		$all = array( 'products' => array(), 'questions' => array() );
		foreach ( array_keys( (array) json_decode( self::options()['mapping'], true ) ) as $form_id ) {
			$map  = self::mapping( $form_id );
			$form = GFAPI::get_form( $form_id );
			if ( $map && $form && 'LEAD' !== $map['intent'] ) {
				$all = array_merge_recursive( $all, self::catalog_of( $form, $map ) );
			}
		}
		$response = self::call( 'POST', 'catalog', $all );
		$body     = $response && ! is_wp_error( $response ) && 200 === (int) wp_remote_retrieve_response_code( $response ) ? json_decode( wp_remote_retrieve_body( $response ), true ) : null;
		self::back( isset( $body['added'] ) ? array( 'copied' => (int) $body['added'] ) : array( 'problem' => 'copy' ) );
	}

	/* ---------------------------------------------------------------- what the visitor sees */

	public static function confirmation( $confirmation, $form, $entry, $ajax = false ) {
		$map = self::mapping( $form['id'] );
		$id  = (int) ( $entry['id'] ?? 0 );
		// No entry: "save and continue". A status already there: a gateway came back to this entry.
		if ( ! $map || ! $id || 'active' !== ( $entry['status'] ?? '' ) || gform_get_meta( $id, self::STATUS ) ) {
			return $confirmation;
		}
		// Going to another page: nobody would see a password, so the coach hands it over.
		$shown = is_string( $confirmation );
		list( $result, $body ) = self::attempt( $form, $entry, $map, $shown ? 'live' : 'retry' );
		if ( ! $shown || 'LEAD' === $map['intent'] ) {
			return $confirmation;
		}
		if ( ! headers_sent() ) {
			nocache_headers();
		}
		$box = self::box( 'sent' === $result ? $body : array( 'status' => 'later' ), $map, $entry );
		return 'replace' === ( $map['confirmation'] ?? 'append' ) ? $box : $confirmation . $box;
	}

	private static function link( $url, $label ) {
		return $url ? '<a class="gymcore-button" style="display:inline-block;margin:4px;padding:10px 18px;border-radius:10px;background:#111;color:#fff;text-decoration:none" target="_blank" rel="noopener noreferrer" href="' . esc_url( $url, array( 'https', 'http' ) ) . '">' . esc_html( $label ) . '</a>' : '';
	}

	private static function box( $body, $map, $entry ) {
		$t     = self::texts();
		$links = '<p>' . self::link( $body['telegram_url'] ?? '', $t['telegram'] ) . self::link( $body['bale_url'] ?? '', $t['bale'] )
			. self::link( $body['login_url'] ?? '', $t['login'] ) . '</p>';
		$open  = '<div class="gymcore-result" dir="rtl" style="margin-top:20px;padding:20px;border:1px solid #ddd;border-radius:14px">';
		if ( 'created' === $body['status'] ) {
			$row  = function ( $label, $value ) {
				return '<p>' . esc_html( $label ) . ': <code dir="ltr" style="font-size:1.15em;user-select:all">' . esc_html( $value ) . '</code></p>';
			};
			$paid = isset( $map['order']['total'] ) && self::money( self::raw( $entry, $map['order']['total'] ), 1 ) > 0;
			return $open . '<h3>' . esc_html( $t['created'] ) . '</h3>' . $row( $t['username'], $body['username'] ) . $row( $t['password'], $body['password'] )
				. '<p><strong>' . esc_html( $t['keep'] ) . '</strong></p><p>' . esc_html( $t['bots'] ) . '</p>' . $links
				. ( $paid ? '<p>' . esc_html( $t['receipt'] ) . '</p>' : '' ) . '</div>';
		}
		if ( 'existing' === $body['status'] ) {
			return $open . '<p>' . esc_html( $t['existing'] ) . '</p>' . $links . '</div>';
		}
		return $open . '<p>' . esc_html( $t['later'] ) . '</p></div>';
	}

	/* ---------------------------------------------------------------- the settings screen */

	public static function menu() {
		add_options_page( 'GymCore Forms', 'GymCore Forms', 'manage_options', 'gymcore-forms', array( __CLASS__, 'page' ) );
	}

	private static function guard( $action ) {
		if ( ! current_user_can( 'manage_options' ) ) {
			wp_die( 'دسترسی ندارید', '', array( 'response' => 403 ) );
		}
		check_admin_referer( $action );
	}

	private static function back( $args ) {
		wp_safe_redirect( add_query_arg( $args, admin_url( 'options-general.php?page=gymcore-forms' ) ) );
		exit;
	}

	/** @return string '' when it is fine, otherwise what is wrong */
	public static function problem( $url, $mapping ) {
		if ( ! self::valid_url( $url ) ) {
			return 'url';
		}
		$all = json_decode( $mapping, true );
		if ( ! is_array( $all ) ) {
			return 'json';
		}
		foreach ( $all as $form_id => $map ) {
			if ( ! ctype_digit( (string) $form_id ) || ! is_array( $map ) || ! in_array( $map['intent'] ?? '', self::INTENTS, true ) ) {
				return 'mapping';
			}
		}
		return '';
	}

	/** The choices of the settings page as a mapping. What the page does not show (a title, a form that is gone) is kept. */
	public static function from_choices( $forms, $mapping ) {
		$all = json_decode( $mapping, true );
		$all = is_array( $all ) ? $all : array();
		foreach ( $forms as $form_id => $chosen ) {
			$chosen = (array) $chosen;
			$intent = (string) ( $chosen['intent'] ?? '' );
			if ( '' === $intent ) {
				unset( $all[ $form_id ] );
				continue;
			}
			$fields = function ( $group, $names ) use ( $chosen ) {
				$found = array();
				foreach ( array_keys( $names ) as $name ) {
					$ids = preg_split( '/,/', preg_replace( '/[^0-9.,]/', '', (string) ( $chosen[ $group ][ $name ] ?? '' ) ), -1, PREG_SPLIT_NO_EMPTY );
					if ( $ids ) {
						$found[ $name ] = 1 === count( $ids ) ? $ids[0] : $ids;
					}
				}
				return $found;
			};
			$person = $fields( 'person', self::PERSON );
			if ( isset( $person['family'] ) ) {
				$person['name'] = array_merge( (array) ( $person['name'] ?? array() ), (array) $person['family'] );
				unset( $person['family'] );
			}
			$map    = array_diff_key( (array) ( $all[ $form_id ] ?? array() ), array_flip( array( 'person', 'measurement', 'order', 'gender_values' ) ) );
			$map    = array_merge( $map, array(
				'intent'        => $intent,
				'confirmation'  => 'replace' === ( $chosen['confirmation'] ?? '' ) ? 'replace' : 'append',
				'person'        => $person,
				'measurement'   => $fields( 'measurement', self::BODY ),
				'gender_values' => array(),
			) );
			foreach ( array( 'MALE', 'FEMALE' ) as $gender ) {
				foreach ( preg_split( '/[,،]/u', (string) ( $chosen['gender'][ $gender ] ?? '' ) ) as $word ) {
					if ( '' !== trim( $word ) ) {
						$map['gender_values'][ trim( $word ) ] = $gender;
					}
				}
			}
			$order = $fields( 'order', self::ORDER );
			if ( $order ) {
				$map['order'] = $order + array( 'divide' => 10 === (int) ( $chosen['divide'] ?? 1 ) ? 10 : 1 ) + ( empty( $chosen['catalog'] ) ? array() : array( 'catalog' => true ) );
			}
			$all[ $form_id ] = $map;
		}
		return (string) wp_json_encode( (object) $all );
	}

	/** What a visitor's field is likely to be, by its label, so a new form starts half filled in. */
	private static function guess( $name, $fields ) {
		$words = array(
			'name' => '/^نام|اسم|^name|first/iu', 'family' => '/خانوادگی|فامیل|last|family/iu', 'phone' => '/موبایل|همراه|تلفن|شماره تماس|phone|mobile/iu',
			'email' => '/ایمیل|email/iu', 'gender' => '/جنسیت|gender/iu', 'birth_date' => '/تولد|birth/iu', 'height_cm' => '/^قد|height/iu', 'job' => '/شغل|job/iu',
			'goal' => '/هدف|goal/iu', 'weight' => '/^وزن|weight/iu', 'chest' => '/سینه|chest/iu', 'waist' => '/کمر|waist/iu', 'abdomen' => '/شکم|abdomen/iu',
			'hip' => '/باسن|hip/iu', 'thigh' => '/ران|thigh/iu', 'calf' => '/ساق|calf/iu', 'biceps' => '/بازو|biceps/iu', 'wrist' => '/مچ|wrist/iu',
		);
		$types = array( 'product' => 'product', 'total' => 'total', 'coupon' => 'coupon' );
		foreach ( $fields as $id => $field ) {
			$is = isset( $types[ $name ] ) ? $types[ $name ] === $field['type'] : ( isset( $words[ $name ] ) && preg_match( $words[ $name ], $field['label'] ) );
			if ( $is && ! ( 'name' === $name && preg_match( $words['family'], $field['label'] ) && false === strpos( $field['label'], ' و ' ) ) ) {
				return (string) $id;
			}
		}
		return '';
	}

	/** The fields a person can point at; the parts of a name field also as one. */
	private static function choosable( $form ) {
		$list = array();
		foreach ( $form['fields'] as $field ) {
			if ( in_array( $field->type, array( 'html', 'section', 'page', 'captcha', 'password', 'creditcard', 'fileupload', 'consent' ), true ) ) {
				continue;
			}
			$parts = 'name' === $field->type && ! empty( $field->inputs ) ? array_filter( $field->inputs, function ( $input ) {
				return empty( $input['isHidden'] );
			} ) : array();
			$id    = $parts ? implode( ',', array_map( function ( $input ) {
				return $input['id'];
			}, $parts ) ) : (string) $field->id;
			$list[ $id ] = array( 'label' => self::label( $field ), 'type' => $field->type );
			foreach ( $parts as $input ) {
				$list[ (string) $input['id'] ] = array( 'label' => self::label( $field ) . ' › ' . ( $input['label'] ?? $input['id'] ), 'type' => 'part' );
			}
		}
		return $list;
	}

	private static function select( $name, $options, $value, $attributes = '' ) {
		$html = '<select name="' . esc_attr( $name ) . '"' . $attributes . '>';
		// A choice made by hand in the advanced box stays, even when this page would not offer it.
		$options = isset( $options[ $value ] ) ? $options : $options + array( $value => 'فیلد ' . $value );
		foreach ( $options as $key => $label ) {
			$html .= '<option value="' . esc_attr( $key ) . '"' . ( (string) $key === (string) $value ? ' selected' : '' ) . '>' . esc_html( $label ) . '</option>';
		}
		return $html . '</select>';
	}

	/** One form's block: what it is for, then which field is which. */
	private static function form_block( $form, $map ) {
		$base    = 'forms[' . (int) $form['id'] . ']';
		$fields  = self::choosable( $form );
		$options = array( '' => '—' );
		foreach ( $fields as $id => $field ) {
			$options[ $id ] = $field['label'];
		}
		$row   = function ( $label, $html ) {
			return '<tr><th scope="row">' . esc_html( $label ) . '</th><td>' . $html . '</td></tr>';
		};
		$group = function ( $key, $names ) use ( $base, $fields, $options, $map, $row ) {
			$html = '';
			foreach ( $names as $name => $label ) {
				$value = 'family' === $name ? '' : implode( ',', (array) ( $map[ $key ][ $name ] ?? '' ) );
				$html .= $row( $label, self::select( $base . "[$key][$name]", $options, $map ? $value : self::guess( $name, $fields ), ' aria-label="' . esc_attr( $label ) . '"' ) );
			}
			return $html;
		};
		$words = function ( $gender, $start ) use ( $map ) {
			return $map ? implode( '، ', array_keys( (array) ( $map['gender_values'] ?? array() ), $gender, true ) ) : $start;
		};
		$text  = function ( $name, $value, $label ) use ( $base ) {
			return '<label>' . esc_html( $label ) . ' <input type="text" name="' . esc_attr( $base . $name ) . '" value="' . esc_attr( $value ) . '"></label> ';
		};
		echo '<details class="gc-form"' . ( $map ? ' open' : '' ) . '><summary><strong>' . esc_html( $form['title'] ) . '</strong> (فرم ' . (int) $form['id'] . ')' . ( $map ? ' ✓' : '' ) . '</summary><table class="form-table">';
		echo $row( 'این فرم برای چیست؟', self::select( $base . '[intent]', array( '' => 'به پنل فرستاده نشود', 'SIGNUP' => 'ثبت‌نام: برایش حساب ساخته شود', 'RENEWAL' => 'تمدید ورزشکار قبلی', 'LEAD' => 'درخواست تماس؛ بدون حساب' ), $map['intent'] ?? '' ) );
		echo $row( 'پیام پایان فرم', self::select( $base . '[confirmation]', array( 'append' => 'بعد از پیام خود فرم', 'replace' => 'به‌جای پیام خود فرم' ), $map['confirmation'] ?? 'append' ) );
		echo '</table><h3>مشخصات</h3><table class="form-table">' . $group( 'person', self::PERSON );
		echo $row( 'جواب‌های جنسیت', $text( '[gender][MALE]', $words( 'MALE', 'مرد، آقا' ), 'مرد:' ) . $text( '[gender][FEMALE]', $words( 'FEMALE', 'زن، خانم' ), 'زن:' ) );
		echo '</table><h3>اندازه‌ها</h3><table class="form-table">' . $group( 'measurement', self::BODY ) . '</table><h3>سفارش</h3><table class="form-table">' . $group( 'order', self::ORDER );
		echo $row( 'قیمت‌های سایت', self::select( $base . '[divide]', array( '1' => 'تومان', '10' => 'ریال' ), (string) ( $map['order']['divide'] ?? 1 ) ) );
		echo $row( 'لیست دوره‌ها', '<label><input type="checkbox" name="' . esc_attr( $base . '[catalog]' ) . '" value="1"' . ( empty( $map['order']['catalog'] ) ? '' : ' checked' ) . '> دوره و قیمت از پنل خوانده شود</label>' );
		echo '</table></details>';
	}

	public static function save() {
		self::guard( 'gymcore_forms_save' );
		$url     = esc_url_raw( trim( wp_unslash( $_POST['url'] ?? '' ) ) );
		// The plain form posts one block of choices per form; the advanced box posts the JSON itself.
		$mapping = isset( $_POST['mapping'] ) ? trim( wp_unslash( $_POST['mapping'] ) ) : self::from_choices( wp_unslash( (array) ( $_POST['forms'] ?? array() ) ), self::options()['mapping'] );
		$problem = self::problem( $url, $mapping );
		if ( $problem ) {
			self::back( array( 'problem' => $problem ) );
		}
		$new = trim( wp_unslash( $_POST['key'] ?? '' ) );
		$key = '' !== $new ? $new : self::options()['key'];
		delete_transient( self::CATALOG );
		update_option( self::OPTION, compact( 'url', 'key', 'mapping' ), false );
		self::back( array( 'saved' => 1 ) );
	}

	/** Entries from before the plugin (as history) and those that never got through (again). */
	public static function send_waiting() {
		self::guard( 'gymcore_forms_send' );
		$sent = 0;
		$left = 0;
		$stop = false;
		foreach ( array_keys( (array) json_decode( self::options()['mapping'], true ) ) as $form_id ) {
			$map  = self::mapping( $form_id );
			$form = GFAPI::get_form( $form_id );
			if ( ! $map || ! $form ) {
				continue;
			}
			$offset = 0;
			do {
				$entries = GFAPI::get_entries( $form_id, array( 'status' => 'active' ), array( 'key' => 'id', 'direction' => 'ASC' ), array( 'offset' => $offset, 'page_size' => 100 ) );
				$entries = is_wp_error( $entries ) ? array() : $entries;
				foreach ( $entries as $entry ) {
					$status = gform_get_meta( $entry['id'], self::STATUS );
					if ( 'sent' === $status ) {
						continue;
					}
					if ( $stop || $sent >= self::BATCH ) {
						++$left;
						continue;
					}
					// One failure means the panel is unreachable or refuses us: don't hammer it.
					$stop = 'sent' !== self::deliver( $form, $entry, $map, $status ? 'retry' : 'import' )[0];
					$stop ? ++$left : ++$sent;
				}
				$offset += 100;
			} while ( 100 === count( $entries ) );
		}
		self::back( array( 'sent' => $sent, 'left' => $left, 'stopped' => $stop ? 1 : 0 ) );
	}

	public static function page() {
		$o        = self::options();
		$problems = array(
			'url'     => 'نشانی پنل درست نیست؛ باید با https شروع شود.',
			'copy'    => 'پنل پاسخ درستی نداد؛ نشانی و کلید را بررسی کنید.',
			'json'    => 'متن JSON درست نیست.',
			'mapping' => 'برای هر فرم باید شمارهٔ فرم و intent یکی از LEAD، SIGNUP یا RENEWAL باشد.',
		);
		echo '<div class="wrap"><h1>GymCore Forms</h1>';
		if ( isset( $_GET['problem'], $problems[ $_GET['problem'] ] ) ) {
			echo '<div class="notice notice-error"><p>' . esc_html( $problems[ $_GET['problem'] ] ) . '</p></div>';
		} elseif ( isset( $_GET['saved'] ) ) {
			echo '<div class="notice notice-success"><p>ذخیره شد.</p></div>';
		} elseif ( isset( $_GET['copied'] ) ) {
			echo '<div class="notice notice-success"><p>' . (int) $_GET['copied'] . ' مورد تازه به پنل اضافه شد.</p></div>';
		} elseif ( isset( $_GET['sent'], $_GET['left'] ) ) {
			$text = sprintf( '%d ورودی فرستاده شد؛ %d ورودی مانده.', (int) $_GET['sent'], (int) $_GET['left'] );
			$text .= empty( $_GET['stopped'] ) ? '' : ' ارسال متوقف شد؛ یادداشت آخرین ورودی را ببینید.';
			echo '<div class="notice notice-info"><p>' . esc_html( $text ) . '</p></div>';
		}
		echo '<form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '"><input type="hidden" name="action" value="gymcore_forms_save">';
		wp_nonce_field( 'gymcore_forms_save' );
		echo '<table class="form-table"><tr><th><label for="gc-url">نشانی پنل</label></th><td><input id="gc-url" class="regular-text" dir="ltr" name="url" value="' . esc_attr( $o['url'] ) . '" placeholder="https://"></td></tr>';
		echo '<tr><th><label for="gc-key">کلید API</label></th><td>';
		if ( defined( 'GYMCORE_FORMS_KEY' ) ) {
			echo 'از wp-config.php خوانده می‌شود.';
		} else {
			echo '<input id="gc-key" class="regular-text" dir="ltr" type="password" name="key" autocomplete="new-password"><p class="description">' . ( $o['key'] ? 'کلید ذخیره شده است؛ خالی بگذارید تا عوض نشود.' : 'در پنل: تنظیمات ← اتصال به وب‌سایت ← ساخت کلید.' ) . '</p>';
		}
		echo '</td></tr></table><h2>فرم‌های سایت</h2>';
		$forms = class_exists( 'GFAPI' ) ? GFAPI::get_forms() : array();
		if ( ! $forms ) {
			echo '<p>هنوز فرمی در Gravity Forms نیست؛ بعد از ساختن فرم، این صفحه را دوباره باز کنید.</p>';
		} else {
			echo '<p>برای هر فرم بگویید چه کار کند و هر اطلاعات در کدام فیلد است. فیلدهایی که انتخاب نکنید هم گم نمی‌شوند؛ به‌عنوان جواب به پنل می‌روند.</p>';
			$all = json_decode( $o['mapping'], true );
			foreach ( $forms as $form ) {
				self::form_block( $form, $all[ (string) $form['id'] ] ?? array() );
			}
		}
		submit_button( 'ذخیره' );
		echo '</form><h2>دوره‌ها و سؤال‌ها</h2><p>دوره‌ها، قیمت‌ها و سؤال‌های این فرم‌ها یک بار به پنل کپی می‌شوند تا سفارش از خود پنل هم ممکن باشد. چیزی که در پنل هست عوض نمی‌شود. بعد از آن با روشن‌کردن «دوره و قیمت از پنل خوانده شود»، فرم سایت دوره و قیمت را از پنل می‌گیرد.</p>';
		echo '<form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '"><input type="hidden" name="action" value="gymcore_forms_copy">';
		wp_nonce_field( 'gymcore_forms_copy' );
		submit_button( 'کپی به پنل', 'secondary' );
		echo '</form><h2>ورودی‌های قبلی و نرسیده</h2><p>ورودی‌های قدیمی فقط به‌عنوان سابقه به پنل می‌روند: نه حسابی ساخته می‌شود و نه پیامی فرستاده می‌شود.</p>';
		echo '<form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '"><input type="hidden" name="action" value="gymcore_forms_send">';
		wp_nonce_field( 'gymcore_forms_send' );
		submit_button( sprintf( 'ارسال %d ورودی بعدی', self::BATCH ), 'secondary' );
		echo '</form>';
		echo '<details><summary>پیشرفته: تنظیم فرم‌ها به شکل JSON</summary><form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '"><input type="hidden" name="action" value="gymcore_forms_save"><input type="hidden" name="url" value="' . esc_attr( $o['url'] ) . '">';
		wp_nonce_field( 'gymcore_forms_save' );
		echo '<textarea aria-label="JSON" class="large-text code" dir="ltr" rows="14" name="mapping">' . esc_textarea( $o['mapping'] ) . '</textarea>';
		submit_button( 'ذخیرهٔ JSON', 'secondary' );
		echo '</form></details>';
		echo '</div>';
	}
}

GymCore_Forms::boot();
